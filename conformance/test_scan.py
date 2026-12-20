"""Selective integer scan checks, including proof of page skipping."""
from decimal import Decimal
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import exact, footer, pack, parse, replace_footer, spec
from conformance.test_matrix import run
from conformance.test_page_index import modify, region
from conformance.test_pages import CORPUS, PQR


def scan(src, column, low, high, bloom=None, *, kind="scan"):
    dst = src.parent / "rows"
    dst.unlink(missing_ok=True)
    result = subprocess.run([PQR, kind, src, dst, str(column), str(low), str(high)],
                            capture_output=True, timeout=5)
    if result.returncode == 1 and not dst.exists():
        raise ValueError(result.stderr.decode().strip())
    result.check_returncode()
    data = dst.read_bytes()
    groups, decoded, skipped = struct.unpack_from("<QQQ", data)
    if bloom is not None and bloom != groups:
        raise AssertionError(f"expected {bloom} Bloom skips, got {groups}")
    return decoded, skipped, list(struct.iter_unpack("<QQ" if kind == "scan-unsigned" else "<Qq", data[24:]))


class Scan(unittest.TestCase):
    def test_selective_scan(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "input"
            table = pa.table({"a": pa.array(range(-512, 512), pa.int32()),
                              "b": [None if i % 5 == 0 or i < 200 else i // 3 for i in range(1024)],
                              "c": [2**63-1, -2**63, None, 7] * 256})
            for version, dictionary, indexed in (("1.0", True, True), ("2.0", False, True),
                                                  ("1.0", False, False), ("2.0", True, False)):
                pq.write_table(table, src, write_page_index=indexed, write_page_checksum=True,
                               use_dictionary=dictionary, data_page_version=version, compression="snappy",
                               row_group_size=353, data_page_size=32, write_batch_size=24)
                for col, low, high in ((0, -102, 1), (1, 213, 213), (2, -2**63, -2**63),
                                       (2, 7, 2**63-1), (1, -5, -1)):
                    with self.subTest(column=col, version=version, indexed=indexed):
                        decoded, skipped, matches = scan(src, col, low, high)
                        self.assertEqual(matches, [(i, v) for i, v in enumerate(table[col].to_pylist())
                                                   if v is not None and low <= v <= high])
                        if not indexed:
                            self.assertEqual(skipped, 0)
                        elif col < 2:
                            self.assertGreater(skipped, 0)
                            if high == -1:
                                self.assertEqual(decoded, 0)

    def test_unsigned_scan(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "input"
            types = [pa.uint8(), pa.uint16(), pa.uint32(), pa.uint64()]
            arrays = {}
            for typ in types:
                mid = 1 << (typ.bit_width - 1)
                values = ([None] * 32 + [0, 1, 2, None] * 16 +
                          [mid - 1, None, mid, mid + 1] * 16 + [2 * mid - 1] * 64)
                arrays[str(typ)] = pa.array(values * 2, typ)
            table = pa.table(arrays)
            for version, dictionary, indexed in (("1.0", True, True), ("2.0", False, True),
                                                  ("1.0", False, False), ("2.0", True, False)):
                pq.write_table(table, src, data_page_version=version, write_page_index=indexed,
                               use_dictionary=dictionary, write_page_checksum=True,
                               compression="snappy", row_group_size=224, data_page_size=32,
                               write_batch_size=16, store_schema=False)
                oracle = pq.read_table(src, page_checksum_verification=True)
                for col, typ in enumerate(types):
                    mid = 1 << (typ.bit_width - 1)
                    for lo, hi in ((0, 0), (mid-1, mid+1), (2*mid-1, 2*mid-1), (0, 2**64-1)):
                        with self.subTest(typ=typ, version=version, indexed=indexed, lo=lo, hi=hi):
                            decoded, skipped, matches = scan(src, col, lo, hi, kind="scan-unsigned")
                            self.assertEqual(matches, [(i, v) for i, v in enumerate(oracle[col].to_pylist())
                                                       if v is not None and lo <= v <= hi])
                            self.assertGreater(decoded, 0)
                            if indexed and lo == 2*mid-1:
                                self.assertGreater(skipped, 0)
                            if not indexed:
                                self.assertEqual(skipped, 0)

    def test_unsigned_scan_rewrites(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "input", Path(d) / "output"
            for typ in (pa.uint32(), pa.uint64()):
                top = (1 << typ.bit_width) - 1
                values = [None] * 3 + [0, 1, 2, 3, top, None, top-1, None, top-1]
                pq.write_table(pa.table({"u": pa.array(values, typ)}), src, store_schema=False,
                               write_statistics=False)
                original = src.read_bytes()
                for annotation in ("logicalType", "converted_type"):
                    meta = footer(original)
                    setattr(meta.schema[1], annotation, None)
                    src.write_bytes(replace_footer(original, meta))
                    for enc in ("plain", "dict", "delta", "split"):
                        with self.subTest(typ=typ, removed=annotation, enc=enc):
                            run(PQR, "physical-indexed", src, dst, enc, "snappy", "3")
                            self.assertEqual(scan(dst, 0, top, top, kind="scan-unsigned"),
                                             (1, 3, [(7, top)]))
                            self.assertEqual(scan(dst, 0, top-1, top, kind="scan-unsigned"),
                                             (2, 2, [(7, top), (9, top-1), (11, top-1)]))
                            self.assertEqual(scan(dst, 0, 0, 0, kind="scan-unsigned"), (1, 3, [(3, 0)]))
                            data = dst.read_bytes()
                            no_order = footer(data)
                            no_order.column_orders = None
                            dst.write_bytes(replace_footer(data, no_order))
                            self.assertEqual(scan(dst, 0, top, top, kind="scan-unsigned"),
                                             (4, 0, [(7, top)]))

    def test_unsigned_scan_guardrails(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "input"
            pq.write_table(pa.table({"u": pa.array([0, 2**32-1], pa.uint32()), "i": [1, 2]}),
                           src, write_page_index=True)
            for col, lo, hi in ((1, 0, 1), (0, 1, 0), (0, -1, 0), (0, 0, 2**64)):
                with self.assertRaises(ValueError):
                    scan(src, col, lo, hi, kind="scan-unsigned")
            self.assertEqual(scan(src, 0, 2**32, 2**64-1, kind="scan-unsigned"), (0, 1, []))
            data = src.read_bytes()
            def reverse(index):
                index.min_values, index.max_values = index.max_values, index.min_values
            src.write_bytes(modify(data, "column_index", reverse))
            with self.assertRaisesRegex(ValueError, "reversed page bounds"):
                scan(src, 0, 0, 2**32-1, kind="scan-unsigned")
            meta = footer(data)
            meta.schema[1].converted_type = 17
            src.write_bytes(replace_footer(data, meta))
            with self.assertRaisesRegex(ValueError, "unsupported integer annotation"):
                scan(src, 0, 0, 1, kind="scan-unsigned")

    def test_temporal_scan(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "input", Path(d) / "output"
            types = [pa.date32(), pa.time32("ms"), pa.time64("us"), pa.time64("ns"),
                     pa.timestamp("ms"), pa.timestamp("us", tz="UTC"), pa.timestamp("ns")]
            arrays = {}
            for typ in types:
                start = 0 if pa.types.is_time(typ) else -10
                last = 86_400_000_000_000 - 1 if typ == pa.time64("ns") else 1000
                values = [start, start+1, None, None, None, None, 5, 6, 7, 12, None, last]
                arrays[str(typ)] = pa.array(values, typ)
            table = pa.table(arrays)
            for indexed in (True, False):
                pq.write_table(table, src, write_statistics=indexed, write_page_index=indexed,
                               write_page_checksum=True, max_rows_per_page=3, write_batch_size=3,
                               row_group_size=6, use_dictionary=False, store_schema=False)
                oracle = pq.read_table(src, page_checksum_verification=True)
                for col, typ in enumerate(types):
                    raw = oracle[col].cast(pa.int32() if typ.bit_width == 32 else pa.int64()).to_pylist()
                    for lo, hi in ((-10, 1), (5, 7), (raw[-1], raw[-1])):
                        with self.subTest(typ=typ, indexed=indexed, lo=lo):
                            hits = scan(src, col, lo, hi, kind="scan-temporal")
                            self.assertEqual(hits[:2], (1, 3) if indexed else (4, 0))
                            self.assertEqual(hits[2], [(i, v) for i, v in enumerate(raw)
                                                       if v is not None and lo <= v <= hi])
            for enc in ("plain", "dict", "delta", "split"):
                run(PQR, "physical-indexed", src, dst, enc, "snappy", "3")
                for col, typ in enumerate(types):
                    with self.subTest(typ=typ, enc=enc):
                        self.assertEqual(scan(dst, col, 6, 7, kind="scan-temporal"),
                                         (1, 3, [(7, 6), (8, 7)]))
                        with self.assertRaisesRegex(ValueError, "unsupported integer annotation"):
                            scan(dst, col, 6, 7)

    def test_temporal_scan_annotations(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "input"
            types = [pa.date32(), pa.time32("ms"), pa.time64("us"), pa.timestamp("ms"), pa.timestamp("us")]
            pq.write_table(pa.table({str(t): pa.array([0, 1, None], t) for t in types}),
                           src, store_schema=False, write_page_index=True)
            data = src.read_bytes()
            meta = footer(data)
            for i, field in enumerate(meta.schema[1:]):
                field.logicalType = None
                field.converted_type = 6 + i
            src.write_bytes(replace_footer(data, meta))
            for col in range(len(types)):
                self.assertEqual(scan(src, col, 1, 1, kind="scan-temporal"), (1, 0, [(1, 1)]))
            meta = footer(data)
            # Both tags fit INT64, but TIME_MICROS and TIMESTAMP_MILLIS disagree.
            meta.schema[4].converted_type = 8
            src.write_bytes(replace_footer(data, meta))
            with self.assertRaisesRegex(ValueError, "unsupported integer annotation"):
                scan(src, 3, 0, 1, kind="scan-temporal")

    def test_apache_decimal_scan(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "input"
            for name in ("int32_decimal", "int64_decimal"):
                src.write_bytes((CORPUS / "data" / (name + ".parquet")).read_bytes())
                values = pq.read_table(src)[0]
                expected = [(i, int(v.scaleb(values.type.scale))) for i, v in enumerate(values.to_pylist())
                            if Decimal("2.01") <= v <= Decimal("6.00")]
                self.assertEqual(scan(src, 0, 201, 600, kind="scan-unscaled")[2], expected)
            for name in ("fixed_length_decimal", "byte_array_decimal"):
                src.write_bytes((CORPUS / "data" / (name + ".parquet")).read_bytes())
                with self.assertRaisesRegex(ValueError, "expected integer column"):
                    scan(src, 0, 201, 600, kind="scan-unscaled")

    def test_unscaled_scan(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "input", Path(d) / "output"
            for precision, scale in ((9, 2), (18, 6)):
                limit = 10**precision - 1
                raw = [-limit, None, -125, None, None, None, -7, 0, 12, 13, 124, limit]
                amounts = [None if v is None else Decimal(v).scaleb(-scale) for v in raw]
                array = pa.array(amounts, pa.decimal128(precision, scale))
                pq.write_table(pa.table({"amount": array}), src, store_decimal_as_integer=True,
                               write_page_index=True, data_page_version="2.0", store_schema=False,
                               max_rows_per_page=3, write_batch_size=3)
                for enc in (None, "plain", "dict", "delta", "split"):
                    path = src
                    if enc:
                        run(PQR, "physical-indexed", src, dst, enc, "snappy", "3")
                        path = dst
                    with self.subTest(precision=precision, enc=enc):
                        self.assertEqual(scan(path, 0, -7, 12, kind="scan-unscaled"),
                                         (1, 3, [(6, -7), (7, 0), (8, 12)]))
                        self.assertEqual(scan(path, 0, -limit, -125, kind="scan-unscaled"),
                                         (1, 3, [(0, -limit), (2, -125)]))
                        self.assertEqual(scan(path, 0, limit, limit, kind="scan-unscaled"),
                                         (1, 3, [(11, limit)]))
                        for kind in ("scan", "scan-temporal", "scan-unsigned"):
                            with self.assertRaisesRegex(ValueError, "unsupported integer annotation"):
                                scan(path, 0, 0, 1, kind=kind)

    def test_required_scan_page_checks(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "input"
            mid = 1 << 63
            schema = pa.schema([pa.field("id", pa.uint64(), nullable=False)])
            table = pa.Table.from_arrays([pa.array(range(mid-32, mid+32), pa.uint64())], schema=schema)
            for version in ("1.0", "2.0"):
                pq.write_table(table, src, data_page_version=version, write_page_checksum=True,
                               write_page_index=True, compression=None, use_dictionary=False,
                               max_rows_per_page=32, write_batch_size=32)
                raw = src.read_bytes()
                chunk = footer(raw).row_groups[0].columns[0]
                first, second = exact(spec.OffsetIndex, region(raw, chunk, "offset_index")).page_locations
                data = bytearray(raw)
                data[second.offset-1] ^= 1
                src.write_bytes(data)
                self.assertEqual(scan(src, 0, mid, mid, kind="scan-unsigned"), (1, 1, [(32, mid)]))
                with self.assertRaisesRegex(ValueError, "checksum"):
                    scan(src, 0, mid-1, mid, kind="scan-unsigned")
                # A smaller count with an unchanged payload still has a valid CRC.
                header, n = parse(spec.PageHeader, raw[first.offset:])
                if version == "1.0":
                    header.data_page_header.num_values -= 1
                else:
                    header.data_page_header_v2.num_values -= 1
                    header.data_page_header_v2.num_rows -= 1
                edited = pack(header)
                self.assertEqual(len(edited), n)
                src.write_bytes(raw[:first.offset] + edited + raw[first.offset+n:])
                with self.assertRaisesRegex(ValueError, "inconsistent PLAIN page size"):
                    scan(src, 0, mid-1, mid, kind="scan-unsigned")
                if version == "2.0":
                    header.data_page_header_v2.num_nulls = 1
                    src.write_bytes(raw[:first.offset] + pack(header) + raw[first.offset+n:])
                    with self.assertRaisesRegex(ValueError, "inconsistent required levels"):
                        scan(src, 0, mid-1, mid, kind="scan-unsigned")

    def test_skip_crc_only_for_pruned_pages(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "input", Path(d) / "output"
            pq.write_table(pa.table({"n": range(256)}), src)
            run(PQR, "snappy", src, dst, "256", "32")
            data = bytearray(dst.read_bytes())
            col = footer(data).row_groups[0].columns[0]
            offsets = exact(spec.OffsetIndex, region(data, col, "offset_index"))
            page = offsets.page_locations[0]
            data[page.offset + page.compressed_page_size - 1] ^= 1
            dst.write_bytes(data)
            self.assertEqual(scan(dst, 0, 101, 102), (1, 7, [(101, 101), (102, 102)]))
            with self.assertRaisesRegex(ValueError, "checksum"):
                scan(dst, 0, 0, 0)
            # Without a declared ordering even apparently valid bounds must
            # not eliminate data. The damaged page must now be visited.
            meta = footer(data)
            meta.column_orders = None
            dst.write_bytes(replace_footer(bytes(data), meta))
            with self.assertRaisesRegex(ValueError, "checksum"):
                scan(dst, 0, 101, 102)

    def test_scan_guardrails(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "input"
            pq.write_table(pa.table({"signed": [1, 2], "unsigned": pa.array([1, 2], pa.uint32()),
                                     "nested": [[1, 2], None]}), src, write_page_index=True)
            self.assertEqual(scan(src, 2, 1, 2)[2], [(0, 1), (0, 2)])
            for col, lo, hi in ((0, 1, 0), (1, 1, 2), (3, 1, 2)):
                with self.assertRaises(ValueError):
                    scan(src, col, lo, hi)
            data = src.read_bytes()
            for change, message in (
                    (lambda x: x.min_values.__setitem__(0, b"x"), "invalid INT64 bound"),
                    (lambda x: x.max_values.__setitem__(0, bytes(8)), "reversed page bounds"),
                    (lambda x: x.null_counts.__setitem__(0, 99), "inconsistent null page")):
                src.write_bytes(modify(data, "column_index", change))
                with self.assertRaisesRegex(ValueError, message):
                    scan(src, 0, 1, 2)

    def test_unsigned_bloom_duckdb(self):
        with tempfile.TemporaryDirectory() as d, duckdb.connect() as db:
            src = Path(d) / "unsigned.parquet"
            types = ("UTINYINT", "USMALLINT", "UINTEGER", "UBIGINT")
            limits = [(1 << bits) - 1 for bits in (8, 16, 32, 64)]
            columns = ", ".join(f"(CASE WHEN i < 2048 THEN 1 ELSE {top} END)::{typ} AS u{i}"
                                for i, (typ, top) in enumerate(zip(types, limits)))
            db.execute(f"COPY (SELECT {columns} FROM range(4096) t(i)) TO ? "
                       "(FORMAT parquet, ROW_GROUP_SIZE 2048)", [str(src)])
            groups = footer(src.read_bytes()).row_groups
            self.assertEqual([g.num_rows for g in groups], [2048, 2048])
            for col, top in enumerate(limits):
                with self.subTest(typ=types[col]):
                    for g in groups:
                        self.assertIsNotNone(g.columns[col].meta_data.bloom_filter_offset)
                    hits = scan(src, col, top, top, bloom=1, kind="scan-unsigned")
                    self.assertEqual(hits[2], [(i, top) for i in range(2048, 4096)])
                    self.assertEqual(scan(src, col, 0, 0, bloom=2, kind="scan-unsigned"), (0, 0, []))
                    self.assertEqual(scan(src, col, top-1, top, bloom=0, kind="scan-unsigned")[2], hits[2])

    def test_bloom_group_pruning(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "input", Path(d) / "output"
            for typ in (pa.int32(), pa.int64()):
                values = [None, -5, 13, 13] * 256 + [7, None, 7, -11]
                pq.write_table(pa.table({"x": pa.array(values, typ)}), src)
                run(PQR, "with-bloom", src, dst)
                data = bytearray(dst.read_bytes())
                meta = footer(data)
                for g in meta.row_groups:
                    col = g.columns[0].meta_data
                    start = col.bloom_filter_offset
                    header, n = parse(spec.BloomFilterHeader, data[start:])
                    self.assertEqual(header.numBytes, 1024)
                    self.assertEqual(n + header.numBytes, col.bloom_filter_length)
                    self.assertIsNotNone(header.algorithm.BLOCK)
                    self.assertIsNotNone(header.hash.XXHASH)
                    self.assertIsNotNone(header.compression.UNCOMPRESSED)
                    data[start+n:start+n+header.numBytes] = b"\xff" * header.numBytes
                self.assertEqual(scan(dst, 0, 7, 7, bloom=1), (1, 0, [(1024, 7), (1026, 7)]))
                self.assertEqual(scan(dst, 0, 0, 0, bloom=2), (0, 0, []))
                self.assertEqual(scan(dst, 0, -11, -11, bloom=1)[2], [(1027, -11)])
                self.assertEqual(scan(dst, 0, 6, 8, bloom=0)[2], [(1024, 7), (1026, 7)])
                dst.write_bytes(data)
                self.assertEqual(scan(dst, 0, 0, 0, bloom=0), (5, 0, []))

    def test_unsigned_delta_wrap(self):
        top, mid = 2**64 - 1, 2**63
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "wrap"
            schema = pa.schema([pa.field("u", pa.uint64(), nullable=False)])
            for version in ("1.0", "2.0"):
                for start, step in ((top-5, 1), (5, -1), (mid-10, 3), (mid+10, -3), (7, mid)):
                    values = [(start+step*i) & top for i in range(513)]
                    table = pa.Table.from_arrays([pa.array(values, pa.uint64())], schema=schema)
                    pq.write_table(table, src, data_page_version=version, write_page_index=True,
                                   write_page_checksum=True, use_dictionary=False, compression="snappy",
                                   column_encoding="DELTA_BINARY_PACKED", row_group_size=261,
                                   max_rows_per_page=131, write_batch_size=131)
                    self.assertTrue(pq.read_table(src, page_checksum_verification=True).equals(table))
                    for lo, hi in ((0, 7), (mid-1, mid+8), (top-7, top), (0, top)):
                        with self.subTest(version=version, step=step, lo=lo):
                            self.assertEqual(scan(src, 0, lo, hi, kind="scan-unsigned")[2],
                                             [(i, v) for i, v in enumerate(values) if lo <= v <= hi])

    def test_delta_scan_padding(self):
        values = [0, 1, 2, 4, 6, 8, 9, 11, 13, 15]
        schema = pa.schema([pa.field("i", pa.int64(), nullable=False)])
        table = pa.Table.from_arrays([pa.array(values)], schema=schema)
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "delta"
            for version in ("1.0", "2.0"):
                pq.write_table(table, src, data_page_version=version, write_page_index=True,
                               compression=None, use_dictionary=False, column_encoding="DELTA_BINARY_PACKED")
                data = src.read_bytes()
                offset = footer(data).row_groups[0].columns[0].meta_data.data_page_offset
                header, size = parse(spec.PageHeader, data[offset:])
                start = offset + size
                # Four 64-value miniblocks. Only the first has payload and
                # only its first nine bits contribute to the result.
                self.assertEqual(header.compressed_page_size, 18)
                self.assertEqual(data[start:start+7], bytes.fromhex("8002 04 0a 00 02 01"))
                edited = bytearray(data)
                edited[start+7:start+10] = bytes([65, 127, 255])
                edited[start+11:start+18] = bytes([255])*7
                src.write_bytes(edited)
                self.assertEqual(scan(src, 0, 0, 15), (1, 0, list(enumerate(values))))
                for at, byte, error in ((3, 9, "invalid delta header"), (6, 65, "delta bit width"),
                                        (6, 2, "truncated input"), (6, 0, "trailing encoded values")):
                    with self.subTest(version=version, at=at, byte=byte):
                        src.write_bytes(data[:start+at] + bytes([byte]) + data[start+at+1:])
                        with self.assertRaisesRegex(ValueError, error):
                            scan(src, 0, 0, 15)
