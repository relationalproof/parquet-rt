"""Variant under repeated ancestors, independent of shredded child cardinality."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import footer, parse, replace_footer, spec
from conformance.test_pages import PQR


META = b"\1\0\0"
PATH = ("events", "list", "element", "list", "element")


def entry(r, d, value=None):
    record = b"" if value is None else META + value
    return struct.pack("<BBQ", r, d, len(record)) + record


def typed(*numbers):
    return {"metadata": META, "typed_value": [{"typed_value": n} for n in numbers]}


def array(*numbers):
    n = len(numbers)
    return bytes([3, n, *range(0, 5*n+1, 5)]) + b"".join(struct.pack("<Bi", 20, v) for v in numbers)


def annotate(src, index):
    data = src.read_bytes()
    meta = footer(data)
    meta.schema[index].logicalType = spec.LogicalType(VARIANT=spec.VariantType(specification_version=1))
    src.write_bytes(replace_footer(data, meta))


class RepeatedVariant(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src, self.out = Path(tmp.name) / "in", Path(tmp.name) / "out"

    def check(self, path, expected, cmd="variant-entries"):
        self.out.unlink(missing_ok=True)
        p = subprocess.run([PQR, cmd, self.src, self.out, *path], capture_output=True, timeout=5)
        if isinstance(expected, str):
            self.assertEqual(p.returncode, 1)
            self.assertIn(expected.encode(), p.stderr)
            self.assertFalse(self.out.exists())
        else:
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(self.out.read_bytes(), expected)

    def test_variant_entries(self):
        elem = pa.field("element", pa.struct([("typed_value", pa.int32())]), nullable=False)
        typ = pa.struct([("typed_value", pa.list_(elem)), ("value", pa.binary()),
                         pa.field("metadata", pa.binary(), nullable=False)])
        rows = [None, [], [None, [], [None, typed(-4, 8), typed()], [typed(3)]],
                [[{"metadata": META}, {"metadata": META, "value": b"\x05x"}]]]
        table = pa.table({"events": pa.array(rows, pa.list_(pa.list_(typ)))})
        expected = (entry(0, 0) + entry(0, 1) + entry(0, 2) + entry(1, 3) + entry(1, 4)
                    + entry(2, 5, array(-4, 8)) + entry(2, 5, array()) + entry(1, 5, array(3))
                    + entry(0, 5, b"\0") + entry(2, 5, b"\x05x"))
        for ver, dictionary in [("1.0", False), ("2.0", True)]:
            pq.write_table(table, self.src, row_group_size=2, store_schema=False,
                           data_page_version=ver, use_dictionary=dictionary)
            annotate(self.src, 5)
            self.check(PATH, expected)
            self.check(PATH, expected, "variant-entries-compatible")
            self.check(PATH, "expected non-repeated", "variants")
            dst = self.src.with_name("shredded")
            subprocess.run([PQR, "shred-lists", self.src, dst, "2", *PATH], check=True, timeout=5)
            back = pq.read_table(dst).column(0).to_pylist()
            self.assertEqual(back[:2], [None, []])
            self.assertEqual(back[2][:2], [None, []])
            self.assertIsNone(back[2][2][0])
            self.assertEqual([v["typed_value"] for v in back[2][2][1]["typed_value"]], [-4, 8])
            self.assertEqual(back[3][0][1]["value"], b"\x05x")
            dst.replace(self.src)
            self.check(PATH, expected)

    def test_variant_map_entries(self):
        typ = pa.struct([("typed_value", pa.int32()), pa.field("metadata", pa.binary(), nullable=False)])
        rows = [[], None, [("a", None), ("b", {"metadata": META, "typed_value": 23})]]
        table = pa.table({"m": pa.array(rows, pa.map_(pa.string(), typ))})
        pq.write_table(table, self.src, store_schema=False)
        annotate(self.src, 4)
        path = ("m", "key_value", "value")
        self.check(path, "invalid Variant value layout")
        self.check(path, entry(0, 1) + entry(0, 0) + entry(0, 2)
                   + entry(1, 3, struct.pack("<Bi", 20, 23)), "variant-entries-compatible")

    def test_variant_ancestor_consistency(self):
        typ = pa.struct([pa.field(k, pa.binary(), nullable=False) for k in ("metadata", "value")])
        item = {"metadata": META, "value": b"\0"}
        rows = [[], [item, item], [item]]
        table = pa.table({"events": pa.array(rows, pa.list_(typ))})
        pq.write_table(table, self.src, store_schema=False, use_dictionary=False, compression="none")
        annotate(self.src, 3)
        original = self.src.read_bytes()
        # Preserve the number of top-level rows and present values. Moving a
        # continuation can still contradict an ancestor or a sibling column.
        for i, bits, error in [(0, 2, "invalid Variant ancestor continuation"),
                               (1, 8, "inconsistent Variant repetition")]:
            data = bytearray(original)
            col = footer(data).row_groups[0].columns[i].meta_data
            pos = col.data_page_offset
            _, n = parse(spec.PageHeader, data[pos:])
            self.assertEqual(data[pos+n:pos+n+6], struct.pack("<IBB", 2, 3, 4))
            data[pos+n+5] = bits
            self.src.write_bytes(data)
            for cmd in ("variant-entries", "variant-entries-compatible"):
                self.check(PATH[:3], error, cmd)
