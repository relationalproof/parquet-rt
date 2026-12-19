"""Reassemble Apache's shredded Parquet rows and compare their binary records."""
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import footer, replace_footer, spec
from conformance.test_pages import CORPUS, PQR

DATA = CORPUS / "shredded_variant"
CASES = [c for c in json.loads((DATA / "cases.json").read_bytes()) if "parquet_file" in c]


def records(case):
    names = case.get("variant_files", [case.get("variant_file")])
    return [(DATA / name).read_bytes() if name else b"" for name in names]


def transport(values):
    return b"".join(struct.pack("<Q", len(v)) + v for v in values)


class Shredding(unittest.TestCase):
    def check(self, src, expected, cmd="variants", path=("var",)):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "records"
            p = subprocess.run([PQR, cmd, src, out, *path], capture_output=True, timeout=5)
            if isinstance(expected, str):
                self.assertEqual(p.returncode, 1)
                self.assertIn(expected.encode(), p.stderr)
                self.assertFalse(out.exists())
            else:
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertEqual(out.read_bytes(), transport(expected))

    def test_shredded_records(self):
        valid = [c for c in CASES if "error_message" not in c and "INVALID" not in c["parquet_file"]]
        self.assertEqual(len(valid), 124)
        with tempfile.TemporaryDirectory() as d:
            for c in valid:
                src = DATA / c["parquet_file"]
                with self.subTest(case=src.name):
                    self.check(src, records(c))
                    dst = Path(d) / "dict"
                    subprocess.run([PQR, "physical-dict", src, dst], check=True, timeout=5)
                    self.check(dst, records(c))

    def test_shredded_rejections(self):
        errors = {40: "conflicting value", 42: "conflicting value", 87: "expected Variant object",
                  127: "unsupported shredded type", 128: "expected Variant object",
                  137: "unsupported shredded type"}
        self.assertEqual({c["case_number"] for c in CASES if "error_message" in c}, errors.keys())
        for c in CASES:
            if "error_message" in c:
                for cmd in ("variants", "variants-compatible"):
                    self.check(DATA / c["parquet_file"], errors[c["case_number"]], cmd)

    def test_shredded_recovery(self):
        recovered = [c for c in CASES if "INVALID" in c["parquet_file"]]
        self.assertEqual(len(recovered), 7)
        for c in recovered:
            src = DATA / c["parquet_file"]
            error = {43: "duplicate shredded", 125: "duplicate shredded", 84: "expected required"}
            self.check(src, error.get(c["case_number"], "invalid Variant value layout"))
            self.check(src, records(c), "variants-compatible")
        successful = [v for c in CASES if "error_message" not in c for v in records(c)]
        self.assertEqual((len(successful), successful.count(b"")), (138, 1))

    def test_unshred_writer(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "rebuilt"
            for c in CASES:
                if "error_message" in c or "INVALID" in c["parquet_file"]:
                    continue
                src = DATA / c["parquet_file"]
                with self.subTest(case=src.name):
                    subprocess.run([PQR, "unshred", src, dst, "var"], check=True, timeout=5)
                    schema = footer(dst.read_bytes()).schema
                    self.assertEqual(schema[1].logicalType.VARIANT.specification_version, 1)
                    self.assertEqual([(x.name, x.repetition_type, x.type) for x in schema[2:]],
                                     [("metadata", 0, 6), ("value", 0, 6)])
                    rows = pq.ParquetFile(dst).read().column(0).to_pylist()
                    self.assertEqual([v["metadata"] + v["value"] if v else b"" for v in rows], records(c))
                    self.check(dst, records(c))

    def test_shredded_schema_order(self):
        # Non-ASCII field names, an optional ancestor, metadata last, and
        # different row groups. Large text requires the four-byte length.
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "input"
            typ = pa.struct([("typed_value", pa.string()), ("value", pa.binary()),
                             pa.field("metadata", pa.binary(), nullable=False)])
            names = b"\x01\x00\x00"
            values = [None, {"事件": None}, {"事件": {"metadata": names, "value": b"\0"}}]
            expected = [b"", b"", names + b"\0"]
            for n in (0, 63, 64, 65536):
                text = b"x"*n
                values.append({"事件": {"metadata": names, "typed_value": text.decode()}})
                expected.append(names + (bytes([1 + n*4]) if n < 64 else struct.pack("<BI", 64, n)) + text)
            arr = pa.array(values, pa.struct([("事件", typ)]))
            pq.write_table(pa.table({"outer": arr}), src, row_group_size=2, store_schema=False)
            data = src.read_bytes()
            meta = footer(data)
            meta.schema[2].logicalType = spec.LogicalType(VARIANT=spec.VariantType(specification_version=1))
            src.write_bytes(replace_footer(data, meta))
            self.check(src, expected, path=("outer", "事件"))
            meta.schema[2].logicalType.VARIANT.specification_version = 2
            src.write_bytes(replace_footer(data, meta))
            self.check(src, "expected non-repeated Variant v1", path=("outer", "事件"))

    def test_shredded_large_arrays(self):
        # Large element counts and offsets are independently sized fields.
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "input"
            element = pa.struct([("typed_value", pa.int32())])
            array = pa.list_(pa.field("element", element, nullable=False))
            typ = pa.struct([pa.field("metadata", pa.binary(), nullable=False),
                             ("value", pa.binary()), ("typed_value", array)])
            names = b"\x01\0\0"
            rows, expected = [], []
            for n in (0, 51, 52, 255, 256, 13108):
                rows.append({"metadata": names, "typed_value": [{"typed_value": i} for i in range(n)]})
                width = max(1, ((5*n).bit_length() + 7)//8)
                tag = 3 + (width-1)*4 + (16 if n > 255 else 0)
                offsets = b"".join((i*5).to_bytes(width, "little") for i in range(n+1))
                body = b"".join(struct.pack("<Bi", 20, i) for i in range(n))
                expected.append(names + bytes([tag]) + n.to_bytes(4 if n > 255 else 1, "little")
                                + offsets + body)
            pq.write_table(pa.table({"var": pa.array(rows, typ)}), src, store_schema=False,
                           data_page_version="2.0", data_page_size=1024, row_group_size=2)
            data = src.read_bytes()
            meta = footer(data)
            meta.schema[1].logicalType = spec.LogicalType(VARIANT=spec.VariantType())
            src.write_bytes(replace_footer(data, meta))
            self.check(src, expected)

    def test_shredded_field_ids(self):
        # Input columns in reverse lexical order. "z" has ID 0, "a" has ID 256.
        keys = [b"z"] + [str(i).encode() for i in range(255)] + [b"a"]
        offsets = [0]
        for k in keys:
            offsets.append(offsets[-1] + len(k))
        names = b"\x41" + struct.pack("<H", len(keys)) + b"".join(
            struct.pack("<H", i) for i in offsets) + b"".join(keys)
        field = pa.struct([("value", pa.binary()), ("typed_value", pa.int32())])
        obj = pa.struct([pa.field(k, field, nullable=False) for k in ("z", "a")])
        typ = pa.struct([("typed_value", obj), pa.field("metadata", pa.binary(), nullable=False),
                         ("value", pa.binary())])
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "input"
            for meta, result in [
                (names, [names + bytes([18, 2, 0, 1, 0, 0, 0, 5, 6, 20, 7, 0, 0, 0, 0])]),
                (b"\1\0\0", "missing Variant key"), (names + b"x", "extra Variant metadata"),
            ]:
                rows = [{"metadata": meta, "typed_value": {"z": {"value": b"\0"},
                                                            "a": {"typed_value": 7}}}]
                pq.write_table(pa.table({"var": pa.array(rows, typ)}), src, store_schema=False)
                data = src.read_bytes()
                footer_data = footer(data)
                footer_data.schema[1].logicalType = spec.LogicalType(VARIANT=spec.VariantType())
                src.write_bytes(replace_footer(data, footer_data))
                self.check(src, result)

    def test_shredded_reject_wrong_children(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "modified"
            data = (DATA / "case-001.parquet").read_bytes()
            for name, tag, error in [
                ("metadata", spec.LogicalType(STRING=spec.StringType()), "invalid Variant child"),
                ("typed_value", spec.LogicalType(MAP=spec.MapType()), "unsupported shredded group"),
            ]:
                m = footer(data)
                child = next(f for f in m.schema if f.name == name)
                child.logicalType, child.converted_type = tag, None
                src.write_bytes(replace_footer(data, m))
                for command in ("variants", "variants-compatible"):
                    self.check(src, error, command)
