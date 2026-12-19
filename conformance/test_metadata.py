"""Inspect footer information independently of page decoding."""
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.test_pages import PQR, CORPUS


def metadata(path):
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "metadata"
        subprocess.run([PQR, "metadata", path, out], check=True, timeout=5)
        with out.open("rb") as f:
            def word():
                return struct.unpack("<Q", f.read(8))[0]

            def bound():
                n = word()
                return None if n == 2**64 - 1 else f.read(n)

            rows, columns, count = word(), word(), word()
            orders = [word() for _ in range(columns)]
            groups = []
            for _ in range(count):
                n = word()
                keys = [(word(), bool(word()), bool(word())) for _ in range(word())]
                chunks = []
                for _ in range(columns):
                    chunk = dict(zip(("values", "data", "dictionary", "bloom", "length",
                                      "offset", "offset_length", "index", "index_length"),
                                     [word() for _ in range(9)]))
                    chunk["stats"] = (word(), bound(), bound()) if word() else None
                    chunks.append(chunk)
                groups.append((n, keys, chunks))
            if f.read(1):
                raise ValueError("trailing metadata")
            return rows, orders, groups


class Footer(unittest.TestCase):
    def test_footer_details(self):
        table = pa.table({"id": list(range(100)) + [None] * 11,
                          "counter": pa.array([-7, 0, 3] * 37, type=pa.int32())})
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "index.parquet"
            pq.write_table(table, src, row_group_size=50, write_page_index=True,
                           sorting_columns=[pq.SortingColumn(0, descending=False, nulls_first=False)],
                           data_page_size=64, write_batch_size=8)
            original = pq.ParquetFile(src).metadata
            rows, orders, groups = metadata(src)
            self.assertEqual(rows, 111)
            self.assertEqual(orders, [1, 1])
            self.assertEqual(len(groups), original.num_row_groups)
            for g, (n, keys, chunks) in enumerate(groups):
                row_group = original.row_group(g)
                self.assertEqual(n, row_group.num_rows)
                self.assertEqual(keys, [(v.column_index, v.descending, v.nulls_first)
                                        for v in row_group.sorting_columns])
                for i, chunk in enumerate(chunks):
                    col = row_group.column(i)
                    self.assertEqual(chunk["values"], col.num_values)
                    self.assertEqual(chunk["data"], col.data_page_offset)
                    self.assertEqual(chunk["dictionary"], col.dictionary_page_offset)
                    self.assertEqual(chunk["offset"] > 0, col.has_offset_index)
                    self.assertEqual(chunk["index"] > 0, col.has_column_index)
                    self.assertGreater(chunk["offset_length"], 0)
                    self.assertGreater(chunk["index_length"], 0)
                    nulls, low, high = chunk["stats"]
                    self.assertEqual(nulls, col.statistics.null_count)
                    for actual, v in [(low, col.statistics.min), (high, col.statistics.max)]:
                        self.assertEqual(actual, None if v is None else v.to_bytes(8 >> i, "little", signed=True))

    def test_bloom_location(self):
        path = CORPUS / "data/data_index_bloom_encoding_with_length.parquet"
        _, _, groups = metadata(path)
        chunk = groups[0][2][0]
        start, length = chunk["bloom"], chunk["length"]
        self.assertGreater(start, 4)
        self.assertGreater(length, 0)
        data = path.read_bytes()[start:start + length]
        self.assertEqual(len(data), length)
        self.assertEqual(data[0], 0x15)  # BloomFilterHeader.numBytes i32

    def test_column_orders(self):
        for name, tag in [("int96_timestamp_order", 3), ("floating_orders_nan_count", 2)]:
            _, orders, _ = metadata(CORPUS / f"data/{name}.parquet")
            self.assertIn(tag, orders)

    def test_bloom_bitset(self):
        from bench import RS
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "input", Path(d) / "output"
            apache = CORPUS / "data/bloom_filter.xxhash.bin"
            subprocess.run([PQR, "bloom", apache, dst, "hello", "parquet", "bloom", "filter"],
                           check=True, timeout=5)
            self.assertEqual(dst.read_bytes(), apache.read_bytes())
            table = pa.table({"id": list(range(2600))})
            pq.write_table(table, src)
            subprocess.run([PQR, "with-bloom", src, dst], check=True, timeout=5)
            self.assertTrue(pq.read_table(dst).equals(table))
            for _, _, chunks in metadata(dst)[2]:
                self.assertGreater(chunks[0]["length"], 1024)
            subprocess.run([RS, "bloom", dst], check=True, timeout=5)

    def test_rewrite_ordering(self):
        from conformance.test_physical import rewrite
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            for fixture, tag in (("int96_timestamp_order", 3), ("floating_orders_nan_count", 2)):
                path = CORPUS / f"data/{fixture}.parquet"
                rewrite(path, dst)
                orders = metadata(dst)[1]
                self.assertIn(tag, orders)
                self.assertEqual(orders, metadata(path)[1])
                # Independently verify the union arm and empty struct bytes.
                data = dst.read_bytes()
                footer = data[-8-int.from_bytes(data[-8:-4], "little"):-8]
                tags = b"".join(bytes([t * 16 + 12, 0, 0]) for t in orders)
                self.assertTrue(footer.endswith(tags + bytes(1)))
            keys = (pq.SortingColumn(0, descending=True, nulls_first=True),
                    pq.SortingColumn(1, descending=False, nulls_first=False))
            for groups, ids in ((1, [None, 2, 2, 1]), (2, [None, 1, None, 2])):
                table = pa.table({"id": ids, "counter": range(4)})
                pq.write_table(table, src, sorting_columns=keys, row_group_size=4 // groups)
                self.assertTrue(rewrite(src, dst).equals(table))
                written = pq.ParquetFile(dst).metadata
                self.assertEqual(written.num_row_groups, 1)
                self.assertEqual(written.row_group(0).sorting_columns, keys if groups == 1 else ())
