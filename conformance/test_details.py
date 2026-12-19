"""Independent checks of optional values returned by the footer inspector."""
from pathlib import Path
import struct
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import footer, replace_footer, spec
from conformance.test_matrix import run
from conformance.test_page_index import word
from conformance.test_pages import CORPUS, PQR


def details(meta):
    out = bytearray()

    def blob(value):
        if isinstance(value, str):
            value = value.encode()
        out.extend(word(None if value is None else len(value)))
        if value:
            out.extend(value)

    def items(values, emit):
        out.extend(word(None if values is None else len(values)))
        for v in values or []:
            emit(v)

    def numbers(*values):
        for n in values:
            out.extend(word(n))

    def pair(entry):
        blob(entry.key)
        blob(entry.value)

    blob(meta.created_by)
    items(meta.key_value_metadata, pair)
    for g in meta.row_groups:
        numbers(g.total_byte_size, g.file_offset, g.total_compressed_size, g.ordinal)
        for c in g.columns:
            m = c.meta_data
            numbers(c.file_offset, m.codec, m.total_uncompressed_size,
                    m.total_compressed_size, m.index_page_offset)
            items(m.encodings, numbers)
            items(m.key_value_metadata, pair)
            items(m.encoding_stats, lambda e: numbers(e.page_type, e.encoding, e.count))
            geo = m.geospatial_statistics
            out.append(geo is not None)
            if geo is not None:
                b = geo.bbox
                out.append(b is not None)
                if b is not None:
                    out.extend(struct.pack("<4d", b.xmin, b.xmax, b.ymin, b.ymax))
                    for value in (b.zmin, b.zmax, b.mmin, b.mmax):
                        out.append(value is not None)
                        if value is not None:
                            out.extend(struct.pack("<d", value))
                items(geo.geospatial_types, lambda v: out.extend(struct.pack("<i", v)))
            size = m.size_statistics
            out.append(size is not None)
            if size is not None:
                numbers(size.unencoded_byte_array_data_bytes)
                items(size.repetition_level_histogram, numbers)
                items(size.definition_level_histogram, numbers)
            stats = m.statistics
            out.append(stats is not None)
            if stats is not None:
                blob(stats.min)
                blob(stats.max)
                numbers(stats.distinct_count, stats.nan_count)
                for flag in (stats.is_min_value_exact, stats.is_max_value_exact):
                    out.append(2 if flag is None else int(flag))
    return bytes(out)


class Details(unittest.TestCase):
    def test_footer_properties(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "in", Path(d) / "out"
            table = pa.table({"col": [["abc", "xyz"], None, [], ["xyz"], ["xy"]]})
            pq.write_table(table, src)
            data = src.read_bytes()
            m = footer(data)
            m.key_value_metadata = [spec.KeyValue(key="資料", value=v) for v in (None, "", "foo")]
            g = m.row_groups[0]
            g.ordinal, g.file_offset = 0, 4
            g.total_compressed_size = g.columns[0].meta_data.total_compressed_size
            col = g.columns[0].meta_data
            self.assertEqual(col.size_statistics.unencoded_byte_array_data_bytes, 11)
            self.assertTrue(col.size_statistics.definition_level_histogram)
            self.assertTrue(col.size_statistics.repetition_level_histogram)
            col.statistics.distinct_count = 3
            col.statistics.is_min_value_exact = False
            col.statistics.is_max_value_exact = True
            src.write_bytes(replace_footer(data, m))
            for path in (src, CORPUS / "data/column_chunk_key_value_metadata.parquet",
                         CORPUS / "data/floating_orders_nan_count.parquet"):
                with self.subTest(name=path.name):
                    run(PQR, "details", path, out)
                    self.assertEqual(out.read_bytes(), details(footer(path.read_bytes())))

    def test_geospatial_statistics(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "out"
            axes = set()
            for path in sorted((CORPUS / "data/geospatial").glob("*.parquet")):
                with self.subTest(name=path.name):
                    run(PQR, "details", path, dst)
                    meta = footer(path.read_bytes())
                    self.assertEqual(dst.read_bytes(), details(meta))
                    for g in meta.row_groups:
                        for c in g.columns:
                            geo = c.meta_data.geospatial_statistics
                            if geo and geo.bbox:
                                axes.update(k for k, v in vars(geo.bbox).items() if v is not None)
            self.assertEqual(axes, {a + b for a in "xyzm" for b in ("min", "max")})
