"""Check inferred Variant columns through the Apache IDL and PyArrow."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import footer, replace_footer, spec
from conformance.test_pages import PQR
from conformance.test_shredding import CASES, DATA, records, transport


def run(cmd, src, dst):
    subprocess.run([PQR, cmd, src, dst, "var"], check=True, timeout=5)


class ShredWriter(unittest.TestCase):
    def test_shred_scalars(self):
        cases = [c for c in CASES if c["test"] == "testShreddedVariantPrimitives"]
        self.assertEqual(len(cases), 34)
        with tempfile.TemporaryDirectory() as d:
            flat, dst, back = [Path(d) / s for s in ("flat", "out", "back")]
            for c in cases:
                src = DATA / c["parquet_file"]
                with self.subTest(case=src.name):
                    # Remove all typed fields before inferring a new schema.
                    run("unshred", src, flat)
                    run("shred", flat, dst)
                    schema = footer(dst.read_bytes()).schema
                    self.assertEqual([(f.name, f.repetition_type) for f in schema[2:]],
                                     [("metadata", 0), ("value", 1), ("typed_value", 1)])
                    reference = pq.ParquetFile(src).read().column(1).combine_chunks()
                    actual = pq.ParquetFile(dst).read().column(0).combine_chunks()
                    for key in ("metadata", "value", "typed_value"):
                        self.assertTrue(actual.field(key).equals(reference.field(key)), key)
                    run("variants", dst, back)
                    self.assertEqual(back.read_bytes(), transport(records(c)))

    def test_shred_records(self):
        with tempfile.TemporaryDirectory() as d:
            dst, back = Path(d) / "out", Path(d) / "back"
            for c in CASES:
                if "error_message" in c or "INVALID" in c["parquet_file"]:
                    continue
                src = DATA / c["parquet_file"]
                with self.subTest(case=src.name):
                    run("shred", src, dst)
                    run("variants", dst, back)
                    self.assertEqual(back.read_bytes(), transport(records(c)))
                    table = pq.ParquetFile(dst).read()
                    self.assertEqual(table.num_rows, len(records(c)))
                    if c["case_number"] in (1, 44, 126, 136):
                        self.assertEqual(table.column(0).to_pylist(),
                                         pq.ParquetFile(src).read().column(1).to_pylist())

    def inferred(self, rows):
        with tempfile.TemporaryDirectory() as d:
            src, dst, back = [Path(d) / s for s in ("src", "out", "back")]
            typ = pa.struct([pa.field(k, pa.binary(), nullable=False) for k in ("metadata", "value")])
            values = [dict(zip(("metadata", "value"), r)) if r else None for r in rows]
            pq.write_table(pa.table({"var": pa.array(values, typ)}), src, store_schema=False)
            data = src.read_bytes()
            meta = footer(data)
            meta.schema[1].logicalType = spec.LogicalType(VARIANT=spec.VariantType(specification_version=1))
            src.write_bytes(replace_footer(data, meta))
            run("shred", src, dst)
            run("variants", dst, back)
            self.assertEqual(back.read_bytes(), transport([b"".join(r) if r else b"" for r in rows]))
            return pq.ParquetFile(dst).read().column(0).to_pylist()

    def test_shred_mixed(self):
        m = b"\1\0\0"
        raw = [b"\0", b"\x0c\xfa", b"\x05x", b"\x10\0\1", b"\x0c\x7f"]
        values = self.inferred([None] + [(m, v) for v in raw])
        self.assertIsNone(values[0])
        self.assertEqual([v["typed_value"] for v in values[1:]], [None, -6, None, None, 127])
        self.assertEqual([v["value"] for v in values[1:]], [raw[0], None, raw[2], raw[3], None])
        dec = [struct.pack("<BBi", 32, scale, n) for scale, n in [(1, 12), (2, 12), (1, 10**9)]]
        values = self.inferred([(m, v) for v in dec])
        self.assertEqual([v["value"] for v in values], [None, dec[1], dec[2]])
        self.assertEqual(self.inferred([]), [])
        self.assertEqual(self.inferred([None, (m, b"\0")]), [None, {"metadata": m, "value": b"\0"}])

    def test_shred_residual_keys(self):
        # The first object selects "a". Subsequent dictionaries use different IDs.
        m1 = b"\1\1\0\1a"
        m2 = b"\1\2\0\1\2za"
        rows = [(m1, bytes([2, 1, 0, 0, 2, 12, 7])),
                (m2, bytes([2, 2, 1, 0, 0, 2, 3, 12, 9, 4])),
                (m2, bytes([2, 1, 0, 0, 1, 4])),
                (m1, bytes([2, 1, 0, 0, 1, 0])),
                (m1, bytes([2, 0, 0])), (m1, b"\0"), None]
        values = self.inferred(rows)
        for i, n in enumerate((7, 9, None, None, None)):
            self.assertEqual(values[i]["typed_value"],
                             {"a": {"typed_value": n, "value": b"\0" if i == 3 else None}})
        self.assertEqual([v["value"] for v in values[:6]],
                         [None, rows[2][1], rows[2][1], None, None, b"\0"])
        self.assertIsNone(values[5]["typed_value"])
        self.assertIsNone(values[6])

    def test_shred_lists(self):
        m = b"\1\0\0"
        empty = bytes([3, 0, 0])
        mixed = bytes([3, 3, 0, 1, 3, 5, 0, 12, 7, 5, 120])
        values = self.inferred([(m, empty), None, (m, b"\0"), (m, mixed)])
        self.assertEqual(values[0]["typed_value"], [])
        self.assertIsNone(values[1])
        self.assertEqual(values[2], {"metadata": m, "value": b"\0", "typed_value": None})
        self.assertEqual(values[3]["typed_value"], [
            {"value": b"\0", "typed_value": None},
            {"value": None, "typed_value": 7},
            {"value": b"\x05x", "typed_value": None},
        ])
        deep = b"\0"
        for _ in range(16):
            deep = bytes([3, 1, 0, len(deep)]) + deep
        self.inferred([(m, deep)])

    def test_shred_key_bound(self):
        m = bytes([17, 17, *range(18)]) + b"abcdefghijklmnopq"
        obj = bytes([2, 17, *range(17), *range(18), *([4]*17)])
        result, = self.inferred([(m, obj)])
        self.assertEqual(list(result["typed_value"]), list("abcdefghijklmnop"))
        self.assertEqual(result["value"], bytes([2, 1, 16, 0, 1, 4]))
