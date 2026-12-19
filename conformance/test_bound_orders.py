"""Independent physical order oracles for indexed V2 rewrites."""
from pathlib import Path
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import exact, footer, replace_footer, spec
from conformance.test_matrix import PQR, run
from conformance.test_page_index import expected, region


class BoundOrders(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src, self.dst, self.back = (Path(tmp.name)/p for p in ("in", "out", "indexes"))

    def rewrite(self, enc, size):
        run(PQR, "physical-indexed", self.src, self.dst, enc, "snappy", str(size))
        data = self.dst.read_bytes()
        run(PQR, "page-index", self.dst, self.back)
        self.assertEqual(self.back.read_bytes(), expected(data))
        meta = footer(data)
        self.assertEqual(meta.column_orders, footer(self.src.read_bytes()).column_orders)
        group, = meta.row_groups
        return [exact(spec.ColumnIndex, region(data, c, "column_index"))
                if c.column_index_offset is not None else None for c in group.columns]

    def check_values(self, idx, pages, encode):
        self.assertEqual(idx.null_counts, [page.count(None) for page in pages])
        dense = [[v for v in page if v is not None] for page in pages]
        self.assertEqual(idx.null_pages, [not part for part in dense])
        self.assertIsNone(idx.nan_counts)
        for op, bounds in [(min, idx.min_values), (max, idx.max_values)]:
            self.assertEqual(bounds, [encode(op(part)) if part else b"" for part in dense])

    def test_unsigned_page_bounds(self):
        types = [pa.uint8(), pa.uint16(), pa.uint32(), pa.uint64()]
        values = []
        for t in types:
            high = 1 << (t.bit_width-1)
            values.append([high, 0, 2*high-1, None, None, None, high-1, None, high+1, 1])
        table = pa.table({str(t): pa.array(v, t) for t, v in zip(types, values)})
        pq.write_table(table, self.src, write_statistics=False, store_schema=False)
        source = self.src.read_bytes()
        for legacy in (False, True):
            meta = footer(source)
            for field in meta.schema[1:]:
                if legacy:
                    field.logicalType = None
                else:
                    field.converted_type = None
            self.src.write_bytes(replace_footer(source, meta))
            for enc in ("plain", "dict", "delta", "split"):
                with self.subTest(enc=enc, legacy=legacy):
                    for t, v, idx in zip(types, values, self.rewrite(enc, 3), strict=True):
                        width = max(4, t.bit_width//8)
                        self.check_values(idx, [v[i:i+3] for i in range(0, len(v), 3)],
                                          lambda n: n.to_bytes(width, "little"))
                    self.assertTrue(pq.read_table(self.dst, page_checksum_verification=True).equals(table))

    def test_temporal_nested_bounds(self):
        signed = [-4, 10, 0, None, -(2**31), 1]
        times = [0, 2, 500, None, 600, 7]
        nested = [None, [], [-2, 1, None], [0], [2, -5], []]
        table = pa.table({"days": pa.array(signed, pa.date32()), "t": pa.array(times, pa.time64("ns")),
                          "ts": pa.array(signed, pa.timestamp("us")), "list": pa.array(nested, pa.list_(pa.int32()))})
        pq.write_table(table, self.src, write_statistics=False)
        pages = [[None, None], [-2, 1, None, 0], [2, -5, None]]
        for enc in ("plain", "delta", "dict", "split"):
            with self.subTest(enc=enc):
                *scalars, items = self.rewrite(enc, 2)
                for idx, values, width in zip(scalars, (signed, times, signed), (4, 8, 8), strict=True):
                    self.check_values(idx, [values[i:i+2] for i in range(0, 6, 2)],
                                      lambda n: n.to_bytes(width, "little", signed=True))
                self.check_values(items, pages, lambda n: n.to_bytes(4, "little", signed=True))
