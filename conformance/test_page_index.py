"""Compare every page-index field with independent Apache IDL parsing."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import exact, footer, pack, replace_footer, spec
from conformance.test_matrix import run
from conformance.test_pages import PQR


def word(n):
    return struct.pack("<Q", (1 << 64) - 1 if n is None else n)


def region(data, chunk, name):
    start = getattr(chunk, name + "_offset")
    return data[start:start + getattr(chunk, name + "_length")]


def expected(data):
    out = bytearray()
    for group in footer(data).row_groups:
        for chunk in group.columns:
            if chunk.offset_index_offset is None:
                out.extend(word(None))
                continue
            offsets = exact(spec.OffsetIndex, region(data, chunk, "offset_index"))
            out.extend(word(len(offsets.page_locations)))
            for p in offsets.page_locations:
                out.extend(struct.pack("<3Q", p.offset, p.compressed_page_size, p.first_row_index))

            def counts(values):
                out.extend(word(None if values is None else len(values)))
                for n in values or []:
                    out.extend(word(n))

            counts(offsets.unencoded_byte_array_data_bytes)
            if chunk.column_index_offset is None:
                out.extend(word(None))
                continue
            col = exact(spec.ColumnIndex, region(data, chunk, "column_index"))
            out.extend(word(col.boundary_order))
            for null, low, high in zip(col.null_pages, col.min_values, col.max_values, strict=True):
                out.append(null)
                out.extend(word(len(low)) + low + word(len(high)) + high)
            counts(col.null_counts)
            counts(col.repetition_level_histograms)
            counts(col.definition_level_histograms)
            counts(col.nan_counts)
    return bytes(out)


def modify(data, name, edit):
    meta = footer(data)
    chunk = meta.row_groups[0].columns[0]
    cls = spec.ColumnIndex if name == "column_index" else spec.OffsetIndex
    index = exact(cls, region(data, chunk, name))
    edit(index)
    block = pack(index)
    start = len(data) - 8 - int.from_bytes(data[-8:-4], "little")
    setattr(chunk, name + "_offset", start)
    setattr(chunk, name + "_length", len(block))
    return replace_footer(data[:start] + block + data[start:], meta)


class PageIndexes(unittest.TestCase):
    def check_indexes(self, src):
        dst = src.parent / "index"
        run(PQR, "page-index", src, dst)
        self.assertEqual(dst.read_bytes(), expected(src.read_bytes()))

    def test_read_page_indexes(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "in"
            table = pa.table({"items": [[1, 2], [], [4], None] * 40, "s": ["xx", None, "", "b"] * 40,
                              "up": range(160), "down": range(160, 0, -1),
                              "mixed": [7] * 40 + [33] * 40 + [-12] * 80})
            for present in (True, False):
                pq.write_table(table, src, write_page_index=present, write_batch_size=8,
                               row_group_size=105, data_page_size=20, use_dictionary=False)
                self.check_indexes(src)
                if present:
                    data = src.read_bytes()
                    chunks = footer(data).row_groups[0].columns
                    cols = [exact(spec.ColumnIndex, region(data, c, "column_index")) for c in chunks]
                    self.assertEqual([c.boundary_order for c in cols[2:]], [1, 2, 0])
                    self.assertTrue(cols[0].repetition_level_histograms)
                    self.assertTrue(cols[0].definition_level_histograms)
                    offsets = exact(spec.OffsetIndex, region(data, chunks[1], "offset_index"))
                    self.assertTrue(offsets.unencoded_byte_array_data_bytes)

    def test_optional_index_fields(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "in"
            pq.write_table(pa.table({"x": [None, 3.0, float("nan"), 4.0]}), src, write_page_index=True)
            data = src.read_bytes()

            def nan_count(idx):
                idx.null_counts = None
                idx.nan_counts = [1]

            src.write_bytes(modify(data, "column_index", nan_count))
            self.check_indexes(src)
            meta = footer(data)
            chunk = meta.row_groups[0].columns[0]
            chunk.column_index_offset = chunk.column_index_length = None
            src.write_bytes(replace_footer(data, meta))
            self.check_indexes(src)

    def test_invalid_page_indexes(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            pq.write_table(pa.table({"x": range(80)}), src, write_page_index=True, use_dictionary=False,
                           data_page_size=32, write_batch_size=8)
            data = src.read_bytes()
            for name, change, error in (
                ("offset_index", lambda x: setattr(x.page_locations[1], "first_row_index", 0), "location"),
                ("offset_index", lambda x: setattr(x.page_locations[0], "compressed_page_size", 99999), "location"),
                ("column_index", lambda x: x.null_pages.pop(), "null page count"),
                ("column_index", lambda x: x.min_values.pop(), "bounds count"),
                ("column_index", lambda x: x.null_counts.pop(), "count length"),
                ("column_index", lambda x: x.null_pages.__setitem__(0, True), "all-null"),
            ):
                with self.subTest(name=name, error=error):
                    src.write_bytes(modify(data, name, change))
                    proc = subprocess.run([PQR, "page-index", src, dst], capture_output=True, timeout=5)
                    self.assertEqual(proc.returncode, 1)
                    self.assertIn(error, proc.stderr.decode())
                    self.assertFalse(dst.exists())

    def test_ordered_index_writer(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "input", Path(d) / "out"
            # Both sequences of bounds advance even though pages overlap.
            up = [0, 100, None, None, 9, 101, 11, 115, 1, 2]
            table = pa.table({"up": up, "down": [-x if x is not None else None for x in up],
                              "mixed": [0, 100, 2, 60, 4, 99, 6, 33, 8, 9]})
            pq.write_table(table, src)
            run(PQR, "snappy", src, dst, "8", "2")
            self.check_indexes(dst)
            self.assertTrue(pq.read_table(dst).equals(table))
            data = dst.read_bytes()
            for g, group in enumerate(footer(data).row_groups):
                self.assertEqual(group.ordinal, g)
                self.assertEqual(group.file_offset, group.columns[0].meta_data.data_page_offset)
                self.assertEqual(group.total_compressed_size,
                                 sum(c.meta_data.total_compressed_size for c in group.columns))
                for i, c in enumerate(group.columns):
                    col = c.meta_data
                    idx = exact(spec.ColumnIndex, region(data, c, "column_index"))
                    self.assertEqual(idx.boundary_order, (1, 2, 0)[i] if g == 0 else 1)
                    values = table[i].slice(8 * g, group.num_rows).to_pylist()
                    pages = [values[k:k+2] for k in range(0, len(values), 2)]
                    nulls = [p.count(None) for p in pages]
                    self.assertEqual(idx.null_counts, nulls)
                    self.assertEqual(idx.null_pages, [n == 2 for n in nulls])
                    self.assertEqual(idx.repetition_level_histograms, [2] * len(pages))
                    self.assertEqual(idx.definition_level_histograms, [v for n in nulls for v in (n, 2-n)])
                    self.assertEqual(col.size_statistics.repetition_level_histogram, [len(values)])
                    self.assertEqual(col.size_statistics.definition_level_histogram,
                                     [sum(nulls), len(values) - sum(nulls)])
                    self.assertEqual([(e.page_type, e.encoding, e.count) for e in col.encoding_stats],
                                     [(spec.PageType.DATA_PAGE_V2, spec.Encoding.PLAIN, len(pages))])
                    self.assertTrue(col.statistics.is_min_value_exact)
                    self.assertTrue(col.statistics.is_max_value_exact)
