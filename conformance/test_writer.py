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
            for codec in ("snappy", "lz4", "gzip", "zstd", "brotli"):
                subprocess.run([PQR, codec, src, dst], check=True, timeout=5)
                meta = pq.ParquetFile(dst).metadata
                col = meta.row_group(0).column(1)
                self.assertEqual(col.compression, codec.upper())
                self.assertLess(col.total_compressed_size, col.total_uncompressed_size)
                self.assertEqual(inspect(dst), expected(table))
                self.assertTrue(pq.read_table(dst, page_checksum_verification=True).equals(table))
                self.assertEqual(duckdb.read_parquet(str(dst)).fetchall(),
                                 list(zip(*[col.to_pylist() for col in table.columns])))

    def test_write_indexes(self):
        from bench import RS
        from conformance.test_metadata import metadata
        with tempfile.TemporaryDirectory() as folder:
            src, dst = Path(folder) / "src.parquet", Path(folder) / "dst.parquet"
            table = integers()
            pq.write_table(table, src)
            for mode, group_size, page_size in [("rewrite", 257, 63), ("snappy", 1024, 256)]:
                subprocess.run([PQR, mode, src, dst], check=True)
                info = pq.ParquetFile(dst).metadata
                self.assertEqual(metadata(dst)[1], [1] * len(table.columns))
                expected_pages = []
                for g in range(info.num_row_groups):
                    group = table.slice(g * group_size, group_size)
                    for c, col in enumerate(group.columns):
                        values = col.to_pylist()
                        valid = [x for x in values if x is not None]
                        stats = info.row_group(g).column(c).statistics
                        self.assertEqual(stats.min, min(valid, default=None))
                        self.assertEqual(stats.max, max(valid, default=None))
                        self.assertEqual(stats.null_count, values.count(None))
                        for first in range(0, len(values), page_size):
                            page = values[first:first + page_size]
                            present = [x for x in page if x is not None]
                            low, high = min(present, default="null"), max(present, default="null")
                            expected_pages.append(f"{g} {c} {first} {page.count(None)} {low} {high}")
                pages = subprocess.check_output([RS, "indexes", dst], text=True).splitlines()
                self.assertEqual(pages, expected_pages)

    def test_large_compressed_pages(self):
        import random
        import pyarrow as pa
        rng = random.Random(1049)
        # One incompressible 128 KiB prefix, then repeated substrings,
        # overlapping matches and an incompressible tail.
        noise = [rng.randrange(-2**63, 2**63) for _ in range(16384)]
        values = noise + list(range(159)) * 150 + [0] * 4096 + noise[:47]
        table = pa.table({"v": values})
        with tempfile.TemporaryDirectory() as folder:
            src, dst = Path(folder) / "src", Path(folder) / "dst"
            pq.write_table(table, src, compression=None, use_dictionary=False)
            for name in ("gzip", "zstd", "snappy", "lz4", "brotli"):
                with self.subTest(codec=name):
                    subprocess.run([PQR, name, src, dst, "50000", "50000"], check=True, timeout=10)
                    meta = pq.ParquetFile(dst).metadata
                    self.assertEqual(meta.num_row_groups, 1)
                    col = meta.row_group(0).column(0)
                    self.assertEqual(col.compression, name.upper())
                    self.assertLess(col.total_compressed_size, col.total_uncompressed_size)
                    self.assertTrue(pq.read_table(dst, page_checksum_verification=True).equals(table))
                    self.assertEqual(inspect(dst), expected(table))

    def test_legacy_lz4_write(self):
        import struct
        import pyarrow as pa
        from conformance.test_wire import single_page
        from conformance.test_pages import decode

        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            raw = bytes(range(256)) * 120
            src.write_bytes(single_page(raw, raw, 0))
            subprocess.run([PQR, "legacy-lz4", src, dst, "8192", "8192"], check=True)
            metadata = pq.ParquetFile(dst).metadata.row_group(0).column(0)
            self.assertIn(b"c0\x15\x0a\x16", dst.read_bytes())  # Compact codec tag 5
            self.assertLess(metadata.total_compressed_size, metadata.total_uncompressed_size)
            page = dst.read_bytes()[4:4 + metadata.total_compressed_size]
            start = page.index(struct.pack(">I", len(raw)))
            length = struct.unpack_from(">I", page, start + 4)[0]
            block = page[start + 8:]
            self.assertEqual(length, len(block))
            self.assertEqual(pa.Codec("lz4_raw").decompress(block, len(raw), asbytes=True), raw)
            self.assertEqual(decode(dst), raw)
            self.assertTrue(pq.read_table(dst, page_checksum_verification=True).equals(pq.read_table(src)))
