"""Range scans of physical leaves with independent value oracles."""
import math
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import footer, replace_footer, spec
from conformance.test_matrix import run
from conformance.test_page_index import modify
from conformance.test_pages import CORPUS, PQR
from conformance.test_scan import scan


def integer(v, padding=0):
    bits = (~v if v < 0 else v).bit_length()
    return v.to_bytes((bits + 8)//8 + padding, "big", signed=True)


class PhysicalScan(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src, self.dst, self.out = (Path(tmp.name)/name for name in ("input", "rewritten", "hits"))

    def binary(self, path, low, high, column=0, bloom=0):
        a, b = path.parent/"lo", path.parent/"hi"
        a.write_bytes(low)
        b.write_bytes(high)
        self.out.unlink(missing_ok=True)
        process = subprocess.run([PQR, "scan-binary", path, self.out, str(column), a, b],
                                 capture_output=True, timeout=10)
        if process.returncode == 1 and not self.out.exists():
            raise ValueError(process.stderr.decode().strip())
        process.check_returncode()
        data = self.out.read_bytes()
        groups, decoded, skipped = struct.unpack_from("<3Q", data)
        self.assertEqual(groups, bloom)
        pos, hits = 24, []
        while pos < len(data):
            row, n = struct.unpack_from("<2Q", data, pos)
            pos += 16
            hits.append((row, data[pos:pos+n]))
            pos += n
        self.assertEqual(pos, len(data))
        return decoded, skipped, hits

    def test_binary_scan(self):
        values = [None]*3 + [b"", b"\0", b"ab", b"bc", None, b"cd", b"\x80", b"\xff", b"\xff\0"]
        fixed = [v.ljust(4, b"\0") if v is not None else None for v in values]
        table = pa.table({"raw": values*2, "fixed": pa.array(fixed*2, pa.binary(4))})
        for version, indexed, dictionary in (("1.0", True, True), ("2.0", True, False),
                                              ("1.0", False, False), ("2.0", False, True)):
            pq.write_table(table, self.src, row_group_size=12, max_rows_per_page=3, write_batch_size=3,
                           data_page_version=version, use_dictionary=dictionary, write_page_index=indexed,
                           write_page_checksum=True, compression="snappy")
            reference = pq.read_table(self.src, page_checksum_verification=True)
            for col in (0, 1):
                for lo, hi in ((b"", b""), (b"b", b"cz"), (b"\x80", b"\xff\xff")):
                    with self.subTest(col=col, version=version, indexed=indexed, low=lo):
                        decoded, skipped, hits = self.binary(self.src, lo, hi, col)
                        self.assertEqual(hits, [(i, v) for i, v in enumerate(reference[col].to_pylist())
                                                if v is not None and lo <= v <= hi])
                        self.assertEqual(decoded+skipped, 8)
                        self.assertEqual(skipped > 0, indexed)

    def test_scan_dictionary_crc(self):
        # A group's dictionary is needed only if a page survives pruning.
        table = pa.table({"b": [b"a", b"b", b"c", b"d", b"x", b"y", b"x", b"z"]})
        for version in ("1.0", "2.0"):
            pq.write_table(table, self.src, row_group_size=4, max_rows_per_page=2, write_batch_size=2,
                           data_page_version=version, use_dictionary=True, write_page_index=True,
                           write_page_checksum=True, compression="snappy")
            raw = bytearray(self.src.read_bytes())
            column = footer(raw).row_groups[1].columns[0].meta_data
            self.assertLess(column.dictionary_page_offset, column.data_page_offset)
            raw[column.data_page_offset-1] ^= 1
            self.dst.write_bytes(raw)
            with self.subTest(version=version):
                self.assertEqual(self.binary(self.dst, b"c", b"c"), (1, 3, [(2, b"c")]))
                with self.assertRaisesRegex(ValueError, "checksum"):
                    self.binary(self.dst, b"z", b"z")
                # The first group already emitted matches when the next dictionary fails.
                with self.assertRaisesRegex(ValueError, "checksum"):
                    self.binary(self.dst, b"c", b"z")

    def test_apache_binary_decimal_scan(self):
        for name in ("fixed_length_decimal", "fixed_length_decimal_legacy", "byte_array_decimal"):
            self.src.write_bytes((CORPUS / "data" / (name+".parquet")).read_bytes())
            col = pq.read_table(self.src)[0]
            expected = [(i, int(v.scaleb(col.type.scale))) for i, v in enumerate(col.to_pylist())
                        if 2 < v <= 6]
            hits = self.binary(self.src, integer(2*10**col.type.scale + 1), integer(6*10**col.type.scale))[2]
            self.assertEqual([(i, int.from_bytes(v, "big", signed=True)) for i, v in hits], expected)

    def test_variable_decimal_scan(self):
        limit = 10**76 - 1
        raw = [-limit, -256, -129, None, None, None, -1, -1, 0, 127, 128, limit]
        values = [None if v is None else integer(v, i%3) for i, v in enumerate(raw)]
        pq.write_table(pa.table({"d": values}), self.src, store_schema=False, write_statistics=False)
        data = self.src.read_bytes()
        meta = footer(data)
        field = meta.schema[1]
        field.precision, field.scale = 76, 4
        field.logicalType = spec.LogicalType(DECIMAL=spec.DecimalType(scale=4, precision=76))
        self.src.write_bytes(replace_footer(data, meta))
        for enc in ("plain", "dict", "length", "delta"):
            run(PQR, "physical-indexed", self.src, self.dst, enc, "snappy", "3")
            for lo, hi, count in ((-1, -1, 1), (-limit, -129, 1), (-129, 127, 3), (1, 99, 0), (128, limit, 1)):
                with self.subTest(enc=enc, lo=lo, hi=hi):
                    self.assertEqual(self.binary(self.dst, integer(lo, 3), integer(hi)),
                                     (count, 4-count, [(i, values[i]) for i, v in enumerate(raw)
                                                       if v is not None and lo <= v <= hi]))
            indexed = self.dst.read_bytes()
            no_order = footer(indexed)
            no_order.column_orders = None
            self.dst.write_bytes(replace_footer(indexed, no_order))
            self.assertEqual(self.binary(self.dst, integer(128), integer(limit))[:2], (4, 0))
        with self.assertRaisesRegex(ValueError, "empty decimal"):
            self.binary(self.src, b"", b"\0")
        with self.assertRaisesRegex(ValueError, "reversed range"):
            self.binary(self.src, b"\0", b"\xff")
        self.dst.write_bytes(modify(indexed, "column_index", lambda x: x.min_values.__setitem__(0, b"")))
        with self.assertRaisesRegex(ValueError, "invalid decimal page"):
            self.binary(self.dst, b"\0", b"\1")

    def test_fixed_decimal_scan(self):
        values = [-128, -2, None, 0, 5, 128, 10**29, 10**30-1]
        table = pa.table({"d": pa.array(values, pa.decimal128(30, 0))})
        pq.write_table(table, self.src, write_statistics=False)
        for enc in ("plain", "dict", "delta", "split"):
            run(PQR, "physical-indexed", self.src, self.dst, enc, "snappy", "2")
            width = footer(self.dst.read_bytes()).schema[1].type_length
            self.assertEqual(self.binary(self.dst, integer(0), integer(5)),
                             (2, 2, [(3, bytes(width)), (4, (5).to_bytes(width, "big"))]))
        pq.write_table(pa.table({"integer": [1], "list": [[b"a"]]}), self.src)
        with self.assertRaisesRegex(ValueError, "unsupported binary"):
            self.binary(self.src, b"", b"z")
        self.assertEqual(self.binary(self.src, b"", b"z", 1)[2], [(0, b"a")])

    def floating(self, path, column, *bounds):
        self.out.unlink(missing_ok=True)
        kind = "scan-float" if bounds else "scan-nan"
        process = subprocess.run([PQR, kind, path, self.out, str(column), *map(str, bounds)],
                                 capture_output=True, timeout=10)
        if process.returncode == 1 and not self.out.exists():
            raise ValueError(process.stderr.decode().strip())
        process.check_returncode()
        data = self.out.read_bytes()
        groups, decoded, skipped = struct.unpack_from("<3Q", data)
        self.assertEqual(groups, 0)
        return decoded, skipped, list(struct.iter_unpack("<Qd" if bounds else "<QQ", data[24:]))

    def test_struct_scan(self):
        fields = pa.struct([("i", pa.int32()), ("u", pa.uint64()), ("b", pa.binary()), ("f", pa.float64())])
        outer = pa.struct([("inner", fields)])
        start = 2**63
        rows = [None, {"inner": None}, {"inner": {}}]
        for j in range(6):
            rows.append({"inner": {"i": j-3, "u": start+j, "b": bytes([j]), "f": j+0.5}})
        rows[4] = {"inner": {}}
        table = pa.table({"s": pa.array(rows*2, outer)})
        for version, indexed, dictionary in (("1.0", True, True), ("2.0", True, False),
                                             ("1.0", False, False), ("2.0", False, True)):
            pq.write_table(table, self.src, row_group_size=9, max_rows_per_page=3, write_batch_size=3,
                           data_page_version=version, use_dictionary=dictionary, write_page_index=indexed,
                           write_page_checksum=True, compression="snappy")
            reference = pq.read_table(self.src, page_checksum_verification=True).flatten().flatten()
            run(PQR, "physical-indexed", self.src, self.dst, "plain", "snappy", "3")
            for path in (self.src, self.dst):
                with self.subTest(version=version, indexed=indexed, path=path):
                    pages = (2, 4) if indexed or path == self.dst else (6, 0)
                    def expected(col):
                        return (*pages, [(i, v) for i, v in enumerate(reference[col].to_pylist())
                                         if i % 9 in (3, 5)])
                    self.assertEqual(scan(path, 0, -3, -1), expected(0))
                    self.assertEqual(scan(path, 1, start, start+2, kind="scan-unsigned"), expected(1))
                    self.assertEqual(self.binary(path, b"\0", b"\2", 2), expected(2))
                    self.assertEqual(self.floating(path, 3, 0.5, 2.5), expected(3))
                    with self.assertRaisesRegex(ValueError, "unsupported integer annotation"):
                        scan(path, 1, 0, 1)

    def test_apache_float_scan(self):
        self.src.write_bytes((CORPUS / "data/floating_orders_nan_count.parquet").read_bytes())
        reference = pq.read_table(self.src)
        run(PQR, "physical-indexed", self.src, self.dst, "dict", "snappy", "2")
        for column, chunked in enumerate(reference.columns):
            array = chunked.combine_chunks()
            size = array.type.bit_width//8
            raw = array.buffers()[1].to_pybytes()
            values = array.to_pylist()
            nans = [(i, int.from_bytes(raw[i*size:i*size+size], "little"))
                    for i, v in enumerate(values) if v is not None and math.isnan(v)]
            for path in (self.src, self.dst):
                with self.subTest(column=column, path=path):
                    self.assertEqual(self.floating(path, column)[2], nans)
                    for lo, hi in ((-math.inf, math.inf), (0, 0), (-2, 3)):
                        actual = self.floating(path, column, lo, hi)[2]
                        expected = [(i, v) for i, v in enumerate(values) if v is not None and lo <= v <= hi]
                        # Preserve the signs of zeros in returned results.
                        self.assertEqual([struct.pack("<Qd", *pair) for pair in actual],
                                         [struct.pack("<Qd", *pair) for pair in expected])
            self.assertEqual(self.floating(self.src, column, -math.inf, math.inf)[:2],
                             (4, 1) if column % 2 == 0 else (5, 0))

    def test_float_scan_orders(self):
        for typ, inf in ((pa.float16(), 0x7c00), (pa.float32(), 0x7f800000),
                         (pa.float64(), 0x7ff0000000000000)):
            width = typ.bit_width//8
            sign = 1 << (typ.bit_width-1)
            bits = [inf + 1, sign + inf + 2, None, None, sign, 0, 1, sign+1, inf, sign+inf]
            valid = sum((v is not None) << i for i, v in enumerate(bits))
            raw = b"".join((v or 0).to_bytes(width, "little") for v in bits)
            array = pa.Array.from_buffers(typ, len(bits), [pa.py_buffer(valid.to_bytes(2, "little")),
                                                           pa.py_buffer(raw)])
            pq.write_table(pa.table({"v": array}), self.src, use_dictionary=False, write_statistics=False)
            data = self.src.read_bytes()
            meta = footer(data)
            meta.column_orders = [spec.ColumnOrder(IEEE_754_TOTAL_ORDER=spec.IEEE754TotalOrder())]
            self.src.write_bytes(replace_footer(data, meta))
            for enc in ("plain", "dict", "split"):
                with self.subTest(typ=typ, enc=enc):
                    run(PQR, "physical-indexed", self.src, self.dst, enc, "snappy", "2")
                    self.assertEqual(self.floating(self.dst, 0),
                                     (1, 4, [(0, inf+1), (1, sign+inf+2)]))
                    decoded, skipped, hits = self.floating(self.dst, 0, -0.0, 0.0)
                    # The subnormal and infinity pairs also straddle zero.
                    self.assertEqual((decoded, skipped), (3, 2))
                    self.assertEqual([(i, math.copysign(1, v)) for i, v in hits], [(4, -1), (5, 1)])
                    tiny = array[6].as_py()
                    self.assertEqual(self.floating(self.dst, 0, tiny, tiny)[2], [(6, tiny)])
                    self.assertEqual(self.floating(self.dst, 0, math.inf, math.inf)[2], [(8, math.inf)])
            no_order = self.dst.read_bytes()
            meta = footer(no_order)
            meta.column_orders = None
            self.dst.write_bytes(replace_footer(no_order, meta))
            self.assertEqual(self.floating(self.dst, 0)[:2], (5, 0))
            self.assertEqual(self.floating(self.dst, 0, 0, 0)[:2], (5, 0))

    def test_float16_all_bits(self):
        # The Python struct module supplies an independent binary16 decoder.
        # Keep NaN bits alongside it because conversion can quiet signaling NaNs.
        raw = b"".join(struct.pack("<H", v) for v in range(65536))
        col = pa.Array.from_buffers(pa.float16(), 65536, [None, pa.py_buffer(raw)])
        pq.write_table(pa.table({"h": col}), self.src, row_group_size=8192,
                       max_rows_per_page=256, write_batch_size=256,
                       use_dictionary=False, write_statistics=False, write_page_checksum=True)
        numeric, nan = [], []
        for bits, (value,) in enumerate(struct.iter_unpack("<e", raw)):
            if math.isnan(value):
                nan.append((bits, bits))
            else:
                numeric.append((bits, struct.pack("<d", value)))
        self.assertEqual(len(nan), 2046)
        meta = footer(self.src.read_bytes())
        meta.column_orders = [spec.ColumnOrder(IEEE_754_TOTAL_ORDER=spec.IEEE754TotalOrder())]
        self.src.write_bytes(replace_footer(self.src.read_bytes(), meta))
        run(PQR, "physical-indexed", self.src, self.dst, "split", "snappy", "256")
        for path in (self.src, self.dst):
            with self.subTest(path=path):
                self.assertEqual(self.floating(path, 0)[2], nan)
                decoded, skipped, hits = self.floating(path, 0, -math.inf, math.inf)
                self.assertEqual((decoded, skipped), (256, 0) if path == self.src else (250, 6))
                self.assertEqual([(i, struct.pack("<d", x)) for i, x in hits], numeric)

    def test_legacy_float_scan_bounds(self):
        pq.write_table(pa.table({"f": [1., math.nan, None, 2.]}), self.src, write_page_index=True)
        data = self.src.read_bytes()

        def legacy(index):
            index.min_values[0] = index.max_values[0] = struct.pack("<d", math.nan)
            index.nan_counts = None

        self.dst.write_bytes(modify(data, "column_index", legacy))
        self.assertEqual(self.floating(self.dst, 0, 2, 2), (1, 0, [(3, 2.)]))
        self.assertEqual(self.floating(self.dst, 0)[2][0][0], 1)
        for lo, hi in ((math.nan, 1), (1, math.nan), (1, -1)):
            with self.assertRaisesRegex(ValueError, "invalid floating range"):
                self.floating(self.dst, 0, lo, hi)
        for edit, error in [(lambda x: x.min_values.__setitem__(0, b"x"), "invalid floating bound"),
                            (lambda x: x.min_values.__setitem__(0, struct.pack("<d", 5)), "reversed"),
                            (lambda x: setattr(x, "nan_counts", [5]), "inconsistent NaN")]:
            self.dst.write_bytes(modify(data, "column_index", edit))
            with self.assertRaisesRegex(ValueError, error):
                self.floating(self.dst, 0, 2, 2)
        pq.write_table(pa.table({"n": [1, 2]}), self.dst)
        with self.assertRaisesRegex(ValueError, "expected floating"):
            self.floating(self.dst, 0)

    def test_decimal_bloom_aliases(self):
        with duckdb.connect() as db:
            db.execute(r"""COPY (SELECT (CASE WHEN i < 2048 THEN '\x00' ELSE '\xFF' END)::BLOB AS v
                           FROM range(4096) t(i)) TO ? (FORMAT PARQUET, ROW_GROUP_SIZE 2048)""", [str(self.src)])
        raw = self.src.read_bytes()
        meta = footer(raw)
        self.assertEqual([g.num_rows for g in meta.row_groups], [2048, 2048])
        self.assertTrue(all(g.columns[0].meta_data.bloom_filter_offset is not None for g in meta.row_groups))
        matches = [(i, b"\xff") for i in range(2048, 4096)]
        self.assertEqual(self.binary(self.src, b"\xff", b"\xff", bloom=1), (1, 0, matches))
        self.assertEqual(self.binary(self.src, b"\0\0", b"\0\0", bloom=2), (0, 0, []))
        # Same physical bytes and filters, but equality is now numeric.
        field = meta.schema[1]
        field.converted_type, field.precision, field.scale = 5, 2, 0
        self.dst.write_bytes(replace_footer(raw, meta))
        self.assertEqual(self.binary(self.dst, b"\xff\xff", b"\xff\xff"), (2, 0, matches))
        self.assertEqual(self.binary(self.dst, b"\0\0", b"\0\0"),
                         (2, 0, [(i, b"\0") for i in range(2048)]))

    def test_bool_scan(self):
        rows = [None, [], [False, None, False], [False], [True, None, True], [True]]
        table = pa.table({"b": pa.array(rows, pa.list_(pa.bool_()))})
        for version in ("1.0", "2.0"):
            pq.write_table(table, self.src, write_page_index=True, write_page_checksum=True,
                           data_page_version=version, max_rows_per_page=2, write_batch_size=2)
            run(PQR, "physical-indexed", self.src, self.dst, "plain", "snappy", "2")
            for path in (self.src, self.dst):
                for lo, hi in [(0, 0), (1, 1), (0, 1)]:
                    with self.subTest(version=version, path=path, low=lo, high=hi):
                        expected = [(i, x) for i, row in enumerate(rows) for x in row or []
                                    if x is not None and lo <= x <= hi]
                        self.assertEqual(scan(path, 0, lo, hi, kind="scan-bool"), (hi-lo+1, 2-hi+lo, expected))
        data = self.dst.read_bytes()
        self.dst.write_bytes(modify(data, "column_index", lambda x: x.min_values.__setitem__(1, b"\2")))
        with self.assertRaisesRegex(ValueError, "invalid BOOLEAN bound"):
            scan(self.dst, 0, 0, 1, kind="scan-bool")
        with self.assertRaisesRegex(ValueError, "reversed range"):
            scan(self.src, 0, 1, 0, kind="scan-bool")

    def int96(self, path, low, high):
        self.out.unlink(missing_ok=True)
        process = subprocess.run([PQR, "scan-int96", path, self.out, "0", *map(str, (*low, *high))],
                                 capture_output=True, timeout=10)
        if process.returncode == 1 and not self.out.exists():
            raise ValueError(process.stderr.decode().strip())
        process.check_returncode()
        data = self.out.read_bytes()
        groups, decoded, skipped = struct.unpack_from("<3Q", data)
        self.assertEqual(groups, 0)
        return decoded, skipped, list(struct.iter_unpack("<Qiq", data[24:]))

    def test_int96_scan(self):
        # Keep signed days and nanoseconds outside the range of epoch timestamps.
        values = [(-2**31, 2**63-1), (-1, 0), None, None,
                  (0, -2**63), (0, -1), (1, 0), (2**31-1, 1)]
        raw = [None if v is None else struct.pack("<qi", v[1], v[0]) for v in values]
        pq.write_table(pa.table({"t": pa.array(raw, pa.binary(12))}), self.src, use_dictionary=False,
                       write_statistics=False, store_schema=False)
        data = self.src.read_bytes()
        meta = footer(data)
        meta.schema[1].type, meta.schema[1].type_length = 3, None
        meta.row_groups[0].columns[0].meta_data.type = 3
        meta.column_orders = [spec.ColumnOrder(INT96_TIMESTAMP_ORDER=spec.Int96TimestampOrder())]
        self.src.write_bytes(replace_footer(data, meta))
        for enc in ("plain", "dict"):
            run(PQR, "physical-indexed", self.src, self.dst, enc, "snappy", "2")
            for lo, hi, pages in [(values[0], values[-1], 3), ((0, -2**63), (0, -1), 1),
                                  ((-1, 0), (0, -2**63), 2), ((0, 0), (0, 7), 0)]:
                expected = [(i, *v) for i, v in enumerate(values) if v and lo <= v <= hi]
                self.assertEqual(self.int96(self.dst, lo, hi), (pages, 4-pages, expected))
        indexed = self.dst.read_bytes()
        damaged = modify(indexed, "column_index", lambda x: x.min_values.__setitem__(0, b"x"))
        self.dst.write_bytes(damaged)
        with self.assertRaisesRegex(ValueError, "invalid INT96 bound"):
            self.int96(self.dst, (0, -1), (0, -1))
        for order in (None, [spec.ColumnOrder(TYPE_ORDER=spec.TypeDefinedOrder())]):
            meta = footer(damaged)
            meta.column_orders = order
            self.dst.write_bytes(replace_footer(damaged, meta))
            self.assertEqual(self.int96(self.dst, (0, -1), (0, -1)), (4, 0, [(5, 0, -1)]))
        with self.assertRaisesRegex(ValueError, "incompatible scan type"):
            scan(self.dst, 0, 0, 1, kind="scan-bool")

    def test_repeated_nan_scan(self):
        # On the first page, nan_count + null_count equals the row count,
        # but the four level positions include two ordinary values as well.
        rows = [[math.nan, 2., None], [2.], [math.nan]*4, [], [0., 2.], [3.]]
        table = pa.table({"f": pa.array(rows, pa.list_(pa.float64()))})
        pq.write_table(table, self.src, write_statistics=False, store_schema=False)
        data = self.src.read_bytes()
        meta = footer(data)
        meta.column_orders = [spec.ColumnOrder(IEEE_754_TOTAL_ORDER=spec.IEEE754TotalOrder())]
        self.src.write_bytes(replace_footer(data, meta))
        run(PQR, "physical-indexed", self.src, self.dst, "plain", "snappy", "2")
        bits = struct.unpack("<Q", struct.pack("<d", math.nan))[0]
        self.assertEqual(self.floating(self.dst, 0, 2, 2), (2, 1, [(0, 2.), (1, 2.), (4, 2.)]))
        self.assertEqual(self.floating(self.dst, 0), (2, 1, [(0, bits)] + [(2, bits)]*4))
