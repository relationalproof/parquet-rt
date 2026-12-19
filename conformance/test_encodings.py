"""Check physical streams against independent writers and known values."""
import random
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.test_pages import CORPUS, inspect


def expected(table):
    return [(field.name, field.type.bit_width // 8, field.nullable, col.to_pylist())
            for field, col in zip(table.schema, table.columns)]


def integers():
    rng = random.Random(729)
    schema = pa.schema([pa.field("n", pa.int32(), nullable=False),
                        pa.field("wide", pa.int64()), pa.field("empty", pa.int32())])
    n = 4099
    a = [rng.randrange(-2**31, 2**31) if i % 3 else 0 for i in range(n)]
    b = [None if i % 4 else (-2**63, 2**63 - 1, 0, -1)[i % 5 % 4] for i in range(n)]
    return pa.Table.from_arrays([a, b, [None] * n], schema=schema)


class Encodings(unittest.TestCase):
    def test_apache_snappy(self):
        for name in ("datapage_v1-snappy-compressed-checksum", "dict-page-offset-zero"):
            path = CORPUS / f"data/{name}.parquet"
            table = pq.read_table(path, page_checksum_verification=True)
            self.assertEqual(inspect(path), expected(table))

    def check_stream(self, codec, encoding):
        table = integers()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "page.parquet"
            for version in ("1.0", "2.0"):
                with self.subTest(codec=codec, version=version, encoding=encoding):
                    pq.write_table(table, path, use_dictionary=False, column_encoding=encoding,
                                   compression=codec, write_page_checksum=True,
                                   data_page_version=version, row_group_size=2049,
                                   data_page_size=256, write_batch_size=128)
                    self.assertEqual(inspect(path), expected(table))

    def test_block_codecs(self):
        for codec in ("snappy", "lz4"):
            self.check_stream(codec, "PLAIN")

    def test_delta_binary_packed(self):
        path = CORPUS / "data/delta_binary_packed.parquet"
        table = pq.read_table(path)
        self.assertEqual(table.shape, (200, 66))
        self.assertEqual(inspect(path), expected(table))
        self.check_stream("snappy", "DELTA_BINARY_PACKED")

    def test_byte_stream_split(self):
        self.check_stream("lz4", "BYTE_STREAM_SPLIT")

    def test_dictionary(self):
        table = integers()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dictionary.parquet"
            for version in ("1.0", "2.0"):
                for codec in (None, "lz4", "snappy"):
                    with self.subTest(codec=codec, version=version):
                        pq.write_table(table, path, use_dictionary=True,
                                       dictionary_pagesize_limit=64, write_batch_size=128,
                                       compression=codec, write_page_checksum=True,
                                       data_page_version=version, row_group_size=2049)
                        col = pq.ParquetFile(path).metadata.row_group(0).column(0)
                        self.assertIn("RLE_DICTIONARY", col.encodings)
                        self.assertEqual(inspect(path), expected(table))

    def test_legacy_dictionary(self):
        path = CORPUS / "data/column_chunk_key_value_metadata.parquet"
        self.assertEqual(inspect(path), expected(pq.read_table(path)))
        table = integers()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.parquet"
            pq.write_table(table, path, version="1.0", use_dictionary=True)
            col = pq.ParquetFile(path).metadata.row_group(0).column(0)
            self.assertIn("PLAIN_DICTIONARY", col.encodings)
            self.assertEqual(inspect(path), expected(table))

    def test_gzip(self):
        self.check_stream("gzip", "PLAIN")
        self.check_stream("gzip", "DELTA_BINARY_PACKED")

    def test_zstd(self):
        path = CORPUS / "data/page_v2_empty_compressed.parquet"
        self.assertEqual(inspect(path), expected(pq.read_table(path)))
        self.check_stream("zstd", "PLAIN")
        self.check_stream("zstd", "DELTA_BINARY_PACKED")

    def test_brotli(self):
        from conformance.test_physical import rewrite
        self.check_stream("brotli", "PLAIN")
        self.check_stream("brotli", "DELTA_BINARY_PACKED")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "in"
            rng = random.Random(993)
            table = pa.table({
                "map": pa.array([[("a" * 4096, 1), ("dictionary", 2)], None, []] * 160,
                                type=pa.map_(pa.string(), pa.int32())),
                "text": ["The quick brown fox and the implementation of compression. " * (i % 9)
                         + str(i) + " document.html" for i in range(480)],
                "data": [rng.randbytes(i % 37) for i in range(480)],
            })
            for quality in (0, 1, 4, 6, 9, 11):
                with self.subTest(quality=quality):
                    pq.write_table(table, path, compression="brotli", compression_level=quality,
                                   use_dictionary=quality % 2 == 0, write_page_checksum=True)
                    self.assertTrue(rewrite(path, Path(d) / "out").equals(table))

    def test_brotli_reference_blocks(self):
        from conformance.test_pages import decode
        from conformance.test_wire import single_page
        rng = random.Random(101)
        text = (b"The quick brown fox jumps over the lazy dog. " * 5000)[:120000]
        low = bytes(rng.randrange(8 if i % 64 else 256) for i in range(160000))
        samples = [text, bytes(range(256)) * 23, rng.randbytes(8000), rng.randbytes(1024) * 64,
                   low, text[:40000] + low + text, bytes(131072)]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "in"
            for quality in (0, 1, 3, 5, 7, 10, 11):
                codec = pa.Codec("brotli", compression_level=quality)
                for i, data in enumerate(samples):
                    with self.subTest(quality=quality, case=i):
                        packed = codec.compress(data, asbytes=True)
                        path.write_bytes(single_page(data, packed, 4))
                        self.assertEqual(decode(path), data)
            data = bytes(131072)
            packed = pa.Codec("brotli").compress(data, asbytes=True)
            for bad in (packed[:-1], packed + b"\0", bytes([17])):
                path.write_bytes(single_page(data, bad, 4))
                with self.assertRaises(ValueError):
                    decode(path)
