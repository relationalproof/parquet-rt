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

    def test_decimal_physical_bounds(self):
        numbers = [-128, 256, -1, None, None, None, -129, -400, -2, 128, 127, 0, 3]
        types = [pa.decimal128(9, 2), pa.decimal128(17, 2), pa.decimal128(30, 2), pa.decimal256(76, 2)]
        table = pa.table({str(t): pa.array(numbers, t) for t in types})
        pq.write_table(table, self.src, write_statistics=False, store_decimal_as_integer=True)
        fields = footer(self.src.read_bytes()).schema[1:]
        self.assertEqual([f.type for f in fields], [1, 2, 7, 7])
        for enc in ("plain", "delta", "dict", "split"):
            with self.subTest(enc=enc):
                for f, idx in zip(fields, self.rewrite(enc, 3), strict=True):
                    width = f.type_length if f.type == 7 else 4 if f.type == 1 else 8
                    self.check_values(idx, [numbers[i:i+3] for i in range(0, len(numbers), 3)],
                                      lambda n: (n*100).to_bytes(width, "big" if f.type == 7 else "little", signed=True))
                self.assertTrue(pq.read_table(self.dst, page_checksum_verification=True).equals(table))

    def test_decimal_variable_bounds(self):
        big = 10**76 - 1
        pages = [[-big, -129, -128], [128, 127, big], [0, -1, 1], [None]*3, [-256, -257, -255],
                 [65536, 1, 256], [-2, -3, -4], [None, big]]
        raw = []
        for part in pages:
            for i, v in enumerate(part):
                if v is None:
                    raw.append(None)
                else:
                    bits = (~v if v < 0 else v).bit_length()
                    raw.append(v.to_bytes((bits+8)//8 + i, "big", signed=True))
        pq.write_table(pa.table({"dec": raw}), self.src, write_statistics=False, store_schema=False)
        source = self.src.read_bytes()
        for legacy in (False, True):
            meta = footer(source)
            field = meta.schema[1]
            field.precision, field.scale = 76, 7
            if legacy:
                field.converted_type = 5
            else:
                field.logicalType = spec.LogicalType(DECIMAL=spec.DecimalType(scale=7, precision=76))
            self.src.write_bytes(replace_footer(source, meta))
            for enc in ("plain", "dict", "length", "delta"):
                with self.subTest(enc=enc, legacy=legacy):
                    idx, = self.rewrite(enc, 3)
                    self.assertEqual(idx.null_counts, [page.count(None) for page in pages])
                    self.assertEqual(idx.null_pages, [all(v is None for v in page) for page in pages])
                    for op, bounds in [(min, idx.min_values), (max, idx.max_values)]:
                        for i, (part, bound) in enumerate(zip(pages, bounds, strict=True)):
                            dense = [v for v in part if v is not None]
                            expected_bound = raw[3*i + part.index(op(dense))] if dense else b""
                            self.assertEqual(bound, expected_bound)
