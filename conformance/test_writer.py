"""Check independently decoded V2 writer output including schema and page CRCs."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

from conformance.test_encodings import expected, integers
from conformance.test_pages import PQR, inspect


class Writer(unittest.TestCase):
    def test_write_table(self):
        with tempfile.TemporaryDirectory() as folder:
            src, dst = Path(folder) / "src.parquet", Path(folder) / "dst.parquet"
            for rows in (0, 1, 7, 257, 4099):
                table = integers().slice(0, rows)
                pq.write_table(table, src)
                subprocess.run([PQR, "rewrite", src, dst], check=True, timeout=5)
                self.assertEqual(inspect(dst), expected(table))
                output = pq.read_table(dst, page_checksum_verification=True)
                self.assertEqual(output.schema, table.schema)
                self.assertTrue(output.equals(table))
                self.assertEqual(duckdb.read_parquet(str(dst)).fetchall(),
                                 list(zip(*[col.to_pylist() for col in table.columns])))
            data = bytearray(dst.read_bytes())
            # Corrupt an actual PLAIN value, independently check that a CRC was emitted.
            word = table[0][1].as_py().to_bytes(4, "little", signed=True)
            data[data.index(word)] ^= 1
            dst.write_bytes(data)
            with self.assertRaisesRegex(OSError, "(?i)checksum|crc"):
                pq.read_table(dst, page_checksum_verification=True)

    def test_write_compressed(self):
        with tempfile.TemporaryDirectory() as folder:
            src, dst = Path(folder) / "src.parquet", Path(folder) / "dst.parquet"
            table = integers()
            pq.write_table(table, src)
            for codec in ("snappy", "lz4"):
                subprocess.run([PQR, codec, src, dst], check=True, timeout=5)
                meta = pq.ParquetFile(dst).metadata
                col = meta.row_group(0).column(1)
                self.assertEqual(col.compression, codec.upper())
                self.assertLess(col.total_compressed_size, col.total_uncompressed_size)
                self.assertEqual(inspect(dst), expected(table))
                self.assertTrue(pq.read_table(dst, page_checksum_verification=True).equals(table))
                self.assertEqual(duckdb.read_parquet(str(dst)).fetchall(),
                                 list(zip(*[col.to_pylist() for col in table.columns])))
