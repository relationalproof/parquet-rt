"""Physical read and rewrite checks. Logical annotations are passed through."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.test_pages import PQR, CORPUS

PHYSICAL = {f"data/{name}.parquet" for name in (
    "alltypes_tiny_pages_plain", "binary", "binary_truncated_min_max", "bson",
    "byte_array_decimal", "datapage_v2_empty_datapage.snappy", "delta_binary_packed",
    "dict-page-offset-zero", "fixed_length_byte_array", "fixed_length_decimal",
    "fixed_length_decimal_legacy", "int32_decimal", "int64_decimal",
    "int32_with_null_pages", "json", "lz4_raw_compressed", "lz4_raw_compressed_larger",
    "overflow_i16_page_cnt",
)}


def rewrite(src, dst):
    subprocess.run([PQR, "physical", src, dst], check=True, timeout=10)
    return pq.read_table(dst)


class Physical(unittest.TestCase):
    def test_physical_fixtures(self):
        with tempfile.TemporaryDirectory() as d:
            for name in sorted(PHYSICAL):
                with self.subTest(file=name):
                    path = CORPUS / name
                    self.assertTrue(rewrite(path, Path(d) / "out").equals(pq.read_table(path)))

    def test_physical_types(self):
        table = pa.table({
            "bit": pa.array([True, False, None] * 31),
            "i32": pa.array([-2**31, None, 2**31 - 1] * 31, pa.int32()),
            "i64": pa.array([None, -2**63, 2**63 - 1] * 31),
            "legacy": pa.array([1, -7, None] * 31, pa.timestamp("ns")),
            "f": pa.array([0.25, -0.0, None] * 31, pa.float32()),
            "d": pa.array([float("inf"), None, -0.0] * 31),
            "bytes": pa.array([b"", None, b"\x00\xff"] * 31),
            "fixed": pa.array([None, b"abc", b"\x00\x00\xff"] * 31, pa.binary(3)),
        })
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            for version in ("1.0", "2.0"):
                for rows in (0, 93):
                    pq.write_table(table.slice(0, rows), src, use_dictionary=False,
                                   use_deprecated_int96_timestamps=True,
                                   row_group_size=11, data_page_version=version)
                    result = rewrite(src, dst)
                    self.assertEqual(pq.ParquetFile(dst).schema.column(3).physical_type, "INT96")
                    self.assertTrue(result.equals(table.slice(0, rows)))
                    if rows:
                        for col in ("d", "f"):
                            self.assertEqual(result[col].drop_null().combine_chunks().buffers()[1].to_pybytes(),
                                             table[col].drop_null().combine_chunks().buffers()[1].to_pybytes())

    def test_physical_split(self):
        table = pa.table({"a": [1.25, -9.5, None], "b": pa.array([b"12", b"34", None], pa.binary(2))})
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            pq.write_table(table, src, column_encoding="BYTE_STREAM_SPLIT", use_dictionary=False)
            self.assertTrue(rewrite(src, dst).equals(table))
