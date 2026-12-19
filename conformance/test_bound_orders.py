"""Independent physical order oracles for indexed V2 rewrites."""
from pathlib import Path
import struct
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import exact, footer, replace_footer, spec
from conformance.test_matrix import PQR, run
from conformance.test_page_index import expected, region
from conformance.test_pages import CORPUS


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

    def test_total_order_page_bounds(self):
        for typ, width, inf, quiet in ((pa.float16(), 2, 0x7c00, 1 << 9),
                                       (pa.float32(), 4, 0x7f800000, 1 << 22),
                                       (pa.float64(), 8, 0x7ff0000000000000, 1 << 51)):
            sign = 1 << (8*width-1)
            neg, pos = sign+inf, inf
            # Explicit IEEE bit patterns, so signaling NaNs never pass through a Python float.
            pages = [[neg+1, neg+quiet+7, neg+quiet+1, None],
                     [pos+quiet+9, pos+1, None, pos+quiet+2],
                     [pos+1, neg+quiet+1, pos+quiet+4, neg+7],
                     [None]*4, [sign, sign, pos+1, None], [0, 0, neg+1, None],
                     [neg+1, 3, sign+5, pos+7], [neg, pos, pos+1, neg+1]]
            extrema = [(neg+quiet+7, neg+1), (pos+1, pos+quiet+9), (neg+quiet+1, pos+quiet+4),
                       (None, None), (sign, sign), (0, 0), (sign+5, 3), (neg, pos)]

            def encode(v):
                return b"" if v is None else v.to_bytes(width, "little")

            for count in (3, 8):
                raw = [n for page in pages[:count] for n in page]
                validity = sum((v is not None) << i for i, v in enumerate(raw))
                values = b"".join(encode(v or 0) for v in raw)
                array = pa.Array.from_buffers(typ, len(raw), [
                    pa.py_buffer(validity.to_bytes((len(raw)+7)//8, "little")), pa.py_buffer(values)])
                pq.write_table(pa.table({"x": array}), self.src, use_dictionary=False, write_statistics=False)
                data = self.src.read_bytes()
                meta = footer(data)
                meta.column_orders = [spec.ColumnOrder(IEEE_754_TOTAL_ORDER=spec.IEEE754TotalOrder())]
                self.src.write_bytes(replace_footer(data, meta))
                whole = (neg+quiet+7, pos+quiet+9) if count == 3 else (neg, pos)
                for enc, size in [("plain", 4), ("split", 4), ("dict", 4), ("plain", 99)]:
                    with self.subTest(typ=typ, count=count, enc=enc, size=size):
                        idx, = self.rewrite(enc, size)
                        bounds = extrema[:count] if size == 4 else [whole]
                        self.assertEqual(idx.min_values, [encode(lo) for lo, hi in bounds])
                        self.assertEqual(idx.max_values, [encode(hi) for lo, hi in bounds])
                        parts = pages[:count] if size == 4 else [raw]
                        self.assertEqual(idx.null_pages, [all(v is None for v in part) for part in parts])
                        self.assertEqual(idx.null_counts, [part.count(None) for part in parts])
                        self.assertEqual(idx.nan_counts, [sum(v is not None and v % sign > inf for v in part)
                                                          for part in parts])
                        stats = footer(self.dst.read_bytes()).row_groups[0].columns[0].meta_data.statistics
                        self.assertEqual((stats.min_value, stats.max_value), tuple(map(encode, whole)))
                        self.assertEqual(stats.nan_count, sum(idx.nan_counts))
                        self.assertTrue(stats.is_min_value_exact and stats.is_max_value_exact)

    def test_int96_page_bounds(self):
        # Avoid timestamp conversion by first writing the exact 12-byte physical payload.
        pages = [[(-1, 12), (0, -5), (-1, -12)], [None]*3,
                 [(4, 1 << 60), (4, -1), (4, 0)], [(-(1 << 31), 0), ((1 << 31)-1, 0)]]

        def encode(value):
            return struct.pack("<qi", value[1], value[0])

        values = [encode(v) if v else None for part in pages for v in part]
        pq.write_table(pa.table({"ts": pa.array(values, pa.binary(12))}), self.src,
                       use_dictionary=False, write_statistics=False, store_schema=False)
        source = self.src.read_bytes()
        meta = footer(source)
        meta.schema[1].type, meta.schema[1].type_length = 3, None
        meta.row_groups[0].columns[0].meta_data.type = 3
        for ordered in (False, True):
            if ordered:
                meta.column_orders = [spec.ColumnOrder(INT96_TIMESTAMP_ORDER=spec.Int96TimestampOrder())]
            self.src.write_bytes(replace_footer(source, meta))
            for enc, size in [("plain", 3), ("dict", 3), ("plain", 50)]:
                with self.subTest(ordered=ordered, enc=enc, size=size):
                    idx, = self.rewrite(enc, size)
                    if ordered:
                        all_values = [v for p in pages for v in p]
                        self.check_values(idx, pages if size == 3 else [all_values], encode)
                        stats = footer(self.dst.read_bytes()).row_groups[0].columns[0].meta_data.statistics
                        self.assertEqual((stats.min_value, stats.max_value), (values[-2], values[-1]))
                    else:
                        self.assertIsNone(idx)

    def test_apache_timestamp_order(self):
        self.src = CORPUS / "data/int96_timestamp_order.parquet"
        source = footer(self.src.read_bytes()).row_groups[0].columns[0].meta_data.statistics
        idx, = self.rewrite("plain", 2)
        self.assertEqual(len(idx.min_values), 2)

        def key(raw):
            nanos, day = struct.unpack("<qi", raw)
            return day, nanos

        self.assertEqual(min(idx.min_values, key=key), source.min_value)
        self.assertEqual(max(idx.max_values, key=key), source.max_value)

    def test_apache_floating_orders(self):
        src = CORPUS / "data/floating_orders_nan_count.parquet"
        original = footer(src.read_bytes())
        for page in (2, 10):
            with self.subTest(page=page):
                run(PQR, "physical-indexed", src, self.dst, "plain", "none", str(page))
                data = self.dst.read_bytes()
                result = footer(data)
                self.assertEqual(original.column_orders, result.column_orders)
                run(PQR, "page-index", self.dst, self.back)
                self.assertEqual(self.back.read_bytes(), expected(data))
                for before, after in zip(original.row_groups, result.row_groups, strict=True):
                    for i, (a, b) in enumerate(zip(before.columns, after.columns, strict=True)):
                        orig = a.meta_data.statistics
                        actual = b.meta_data.statistics
                        self.assertEqual(actual.nan_count, orig.nan_count)
                        if i % 2 == 0:
                            self.assertEqual((actual.min_value, actual.max_value), (orig.min_value, orig.max_value))
                            idx = exact(spec.ColumnIndex, region(data, b, "column_index"))
                            self.assertEqual(sum(idx.nan_counts), orig.nan_count)
                            if page == 10:
                                self.assertEqual(idx.min_values, [orig.min_value])
                                self.assertEqual(idx.max_values, [orig.max_value])
                        elif orig.nan_count == before.num_rows:
                            self.assertIsNone(b.column_index_offset)
