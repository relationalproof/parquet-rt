"""Check trusted metadata transfer and regeneration across layout changes."""
from pathlib import Path
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import footer, parse, replace_footer, spec
from conformance.test_matrix import run
from conformance.test_pages import CORPUS, PQR


class Properties(unittest.TestCase):
    def check_rewrite(self, src, dst):
        run(PQR, "physical-properties", src, dst)
        data = dst.read_bytes()
        before, after = footer(src.read_bytes()), footer(data)
        self.assertEqual(after.created_by, "parquet-rt")
        for key in ("num_rows", "schema", "key_value_metadata", "column_orders"):
            self.assertEqual(getattr(before, key), getattr(after, key))
        pos = 4
        for old, new in zip(before.row_groups, after.row_groups, strict=True):
            self.assertEqual(new.file_offset, pos)
            self.assertEqual((old.num_rows, old.sorting_columns), (new.num_rows, new.sorting_columns))
            for left, right in zip(old.columns, new.columns, strict=True):
                a, b = left.meta_data, right.meta_data
                for name in ("type", "path_in_schema", "num_values", "key_value_metadata", "statistics",
                             "size_statistics", "geospatial_statistics"):
                    self.assertEqual(getattr(a, name), getattr(b, name), name)
                self.assertIsNone(right.column_index_offset)
                self.assertIsNone(right.offset_index_offset)
                self.assertIsNone(b.bloom_filter_offset)
                encodings = []
                start = pos
                if b.dictionary_page_offset is not None:
                    self.assertEqual(b.dictionary_page_offset, pos)
                    header, n = parse(spec.PageHeader, data[pos:])
                    encodings.append((header.type, header.dictionary_page_header.encoding, 1))
                    pos += n + header.compressed_page_size
                self.assertEqual(b.data_page_offset, pos)
                header, n = parse(spec.PageHeader, data[pos:])
                self.assertEqual(header.data_page_header.statistics, a.statistics)
                encodings.append((header.type, header.data_page_header.encoding, 1))
                self.assertEqual([(e.page_type, e.encoding, e.count) for e in b.encoding_stats], encodings)
                pos += n + header.compressed_page_size
                self.assertEqual(b.total_compressed_size, pos - start)
                self.assertEqual(b.total_uncompressed_size, pos - start)
            self.assertEqual(new.total_byte_size, pos - new.file_offset)
            self.assertEqual(new.total_compressed_size, new.total_byte_size)
        self.assertEqual(pos, len(data) - 8 - int.from_bytes(data[-8:-4], "little"))
        original = pq.ParquetFile(src).read()
        actual = pq.ParquetFile(dst).read()
        self.assertTrue(actual.schema.equals(original.schema, check_metadata=True))
        for x, y in zip(original.columns, actual.columns, strict=True):
            if pa.types.is_floating(x.type):
                self.assertTrue(x.is_null().equals(y.is_null()))
                self.assertEqual(x.drop_null().combine_chunks().buffers()[1].to_pybytes(),
                                 y.drop_null().combine_chunks().buffers()[1].to_pybytes())
            else:
                self.assertTrue(x.equals(y))

    def test_property_rewrite(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "input", Path(d) / "out"
            table = pa.table({"id": range(75), "nested": [["x", None, "b"], ["x"], []] * 25,
                              "flag": [None, True, False] * 25})
            table = table.replace_schema_metadata({"key": "值"})
            for n in (0, 75):
                pq.write_table(table.slice(0, n), src, row_group_size=32, write_page_index=True,
                               sorting_columns=[pq.SortingColumn(0)], write_batch_size=3, data_page_size=24)
                data = src.read_bytes()
                meta = footer(data)
                if n:
                    for i, group in enumerate(meta.row_groups):
                        col = group.columns[0].meta_data
                        col.key_value_metadata = [spec.KeyValue(key="dup", value=v) for v in ("", None, str(i))]
                        col.statistics.distinct_count = group.num_rows
                        col.statistics.is_min_value_exact = True
                        col.statistics.is_max_value_exact = False
                src.write_bytes(replace_footer(data, meta))
                self.check_rewrite(src, out)
            for name in ("column_chunk_key_value_metadata", "floating_orders_nan_count"):
                with self.subTest(name=name):
                    self.check_rewrite(CORPUS / f"data/{name}.parquet", out)

    def test_geo_rewrite(self):
        with tempfile.TemporaryDirectory() as d:
            for src in sorted((CORPUS / "data/geospatial").glob("*.parquet")):
                with self.subTest(name=src.name):
                    self.check_rewrite(src, Path(d) / "out")
