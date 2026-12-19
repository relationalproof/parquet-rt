"""Cross-check encoded V2 chunks with Apache IDL, PyArrow and the physical reader."""
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import check_page_encodings, exact, footer, level_stream, parse, replace_footer, spec
from conformance.test_alp import decode_vectors
from conformance.test_matrix import PQR, run
from conformance.test_page_index import expected as expected_indexes, region
from conformance.test_scan import scan


def fixture():
    def col(t, *items):
        return pa.array(list(items) * 71, type=t)

    # One top-level column per physical type plus a nested leaf and an all-null leaf.
    return pa.table({
        "b": col(pa.bool_(), True, False, None, False),
        "i": col(pa.int32(), -2**31, 0, None, 2**31-1),
        "l": col(pa.int64(), -2**63, None, 17, 2**63-1),
        "t": col(pa.timestamp("ns"), 0, None, 2**40, 25),
        "f": col(pa.float32(), -0., None, 1.25, 0.),
        "d": col(pa.float64(), None, 0.1, 100., -1.25),
        "s": col(pa.string(), "", "火車", None, "火星"),
        "x": col(pa.binary(5), b"abcde", b"abcxy", None, b"abcde"),
        "nested": col(pa.list_(pa.list_(pa.int32())), None, [], [None, []], [[1, None], [2]]),
        "nulls": col(pa.int32(), None, None, None, None),
    })


ENCODINGS = {
    "plain": [0]*10,
    "dict": [0, 8, 8, 8, 8, 8, 8, 8, 8, 0],
    "delta": [0, 5, 5, 0, 0, 0, 7, 7, 5, 5],
    "length": [0, 0, 0, 0, 0, 0, 6, 0, 0, 0],
    "split": [0, 9, 9, 0, 9, 9, 0, 9, 9, 0],
    "alp": [0, 0, 0, 0, 10, 10, 0, 0, 0, 0],
}


class PhysicalV2(unittest.TestCase):
    def check_pages(self, src, dst, enc, codec, indexed):
        data = dst.read_bytes()
        before, after = footer(src.read_bytes()), footer(data)
        self.assertEqual(before.schema, after.schema)
        self.assertEqual(before.key_value_metadata, after.key_value_metadata)
        self.assertEqual([s.type for s in after.schema if s.type is not None][:8], list(range(8)))
        compressed = 0
        first = 0
        for old, group in zip(before.row_groups, after.row_groups, strict=True):
            self.assertEqual(group.num_rows, old.num_rows)
            pos = group.file_offset
            raw = 0
            for i, chunk in enumerate(group.columns):
                col = chunk.meta_data
                self.assertEqual(col.codec, codec)
                start = pos
                uncompressed = 0
                observed = []
                expected = ENCODINGS[enc][i]
                self.assertEqual(col.dictionary_page_offset, pos if expected == 8 else None)
                for kind in ([2, 3] if expected == 8 else [3]):
                    if kind == 3:
                        self.assertEqual(pos, col.data_page_offset)
                    h, n = parse(spec.PageHeader, data[pos:])
                    self.assertEqual(h.type, kind)
                    size = n + h.compressed_page_size
                    body = data[pos+n:pos+size]
                    self.assertEqual(h.crc & 0xffffffff, zlib.crc32(body))
                    pos += size
                    uncompressed += n + h.uncompressed_page_size
                    if kind == 2:
                        self.assertEqual(h.dictionary_page_header.encoding, 0)
                        observed.append((kind, 0))
                        continue
                    page = h.data_page_header_v2
                    observed.append((kind, page.encoding))
                    self.assertEqual(page.encoding, expected)
                    self.assertEqual(page.statistics, None if indexed else col.statistics)
                    self.assertEqual((page.num_rows, page.num_values), (group.num_rows, col.num_values))
                    r = page.repetition_levels_byte_length
                    d = page.definition_levels_byte_length
                    self.assertEqual(bool(r), i == 8)
                    levels = level_stream(body[r:r+d], 3 if i == 8 else 1, page.num_values)
                    if i == 8:
                        reps = level_stream(body[:r], 2, page.num_values)
                        items = range(first, first + group.num_rows)
                        self.assertEqual(list(reps), [x for j in items for x in ([0], [0], [0, 1], [0, 2, 1])[j%4]])
                        self.assertEqual(list(levels), [x for j in items for x in ([0], [1], [2, 3], [5, 4, 5])[j%4]])
                    self.assertEqual(page.num_nulls, page.num_values - levels.count(5 if i == 8 else 1))
                    self.assertEqual(page.is_compressed, h.compressed_page_size < h.uncompressed_page_size)
                    compressed += int(page.is_compressed)
                    if expected == 10:
                        payload = body[r+d:]
                        if page.is_compressed:
                            payload = pa.Codec("snappy").decompress(
                                payload, h.uncompressed_page_size-r-d, asbytes=True)
                        fmt = "<f" if i == 4 else "<d"
                        values = fixture()[i].slice(first, group.num_rows).drop_null().to_pylist()
                        self.assertEqual(decode_vectors(payload, fmt, len(values)),
                                         b"".join(struct.pack(fmt, v) for v in values))
                    if indexed:
                        offsets = exact(spec.OffsetIndex, region(data, chunk, "offset_index"))
                        location, = offsets.page_locations
                        self.assertEqual((location.first_row_index, location.offset, location.compressed_page_size),
                                         (0, col.data_page_offset, size))
                    else:
                        self.assertIsNone(chunk.offset_index_offset)
                        self.assertIsNone(chunk.column_index_offset)
                check_page_encodings(col, observed)
                self.assertEqual((col.total_compressed_size, col.total_uncompressed_size), (pos-start, uncompressed))
                raw += uncompressed
            self.assertEqual((group.total_byte_size, group.total_compressed_size), (raw, pos-group.file_offset))
            first += group.num_rows
        self.assertEqual(compressed > 0, codec != 0)

    def test_physical_v2_encodings(self):
        table = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            src, dst, back = [Path(tmp)/name for name in ("input", "file", "back")]
            pq.write_table(table, src, row_group_size=143, use_deprecated_int96_timestamps=True)
            for enc in ENCODINGS:
                for codec, tag in (("none", 0), ("snappy", 1)):
                    for indexed in (False, True):
                        with self.subTest(enc=enc, codec=codec, indexed=indexed):
                            run(PQR, "physical-indexed" if indexed else "physical-v2", src, dst, enc, codec)
                            self.check_pages(src, dst, enc, tag, indexed)
                            run(PQR, "physical", dst, back)
                            self.assertTrue(pq.read_table(back).equals(table))
                            if enc != "alp":
                                self.assertTrue(pq.read_table(dst, page_checksum_verification=True).equals(table))

    def test_physical_v2_codecs(self):
        table = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            src, dst, back = [Path(tmp)/name for name in ("input", "file", "back")]
            pq.write_table(table, src, use_deprecated_int96_timestamps=True)
            for codec, tag in (("gzip", 2), ("lzo", 3), ("brotli", 4), ("legacy-lz4", 5), ("zstd", 6), ("lz4", 7)):
                with self.subTest(codec=codec):
                    run(PQR, "physical-indexed", src, dst, "dict", codec)
                    self.check_pages(src, dst, "dict", tag, True)
                    run(PQR, "physical", dst, back)
                    self.assertTrue(pq.read_table(back).equals(table))
                    if codec not in ("lzo", "legacy-lz4"):
                        self.assertTrue(pq.read_table(dst, page_checksum_verification=True).equals(table))

    def test_physical_v2_dictionary_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp)/"input", Path(tmp)/"file"
            values = [None if i % 11 == 0 else (i//1024)*100 + i%17 for i in range(3072)]
            pq.write_table(pa.table({"x": values}), src, row_group_size=1024)
            run(PQR, "physical-indexed", src, dst, "dict", "snappy")
            data = dst.read_bytes()
            middle = footer(data).row_groups[1].columns[0].meta_data
            expected = [(i, v) for i, v in enumerate(values) if v == 109]
            self.assertEqual(scan(dst, 0, 109, 109), (1, 2, expected))
            for offset in (middle.dictionary_page_offset, middle.data_page_offset):
                h, n = parse(spec.PageHeader, data[offset:])
                damaged = bytearray(data)
                damaged[offset+n+h.compressed_page_size-1] ^= 1
                dst.write_bytes(damaged)
                with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                    scan(dst, 0, 109, 109)

    def check_multiple(self, file, table, enc, limit, indexed):
        data = file.read_bytes()
        base = 0
        for g in footer(data).row_groups:
            pos = g.file_offset
            group_raw = 0
            for i, chunk in enumerate(g.columns):
                col = chunk.meta_data
                observed, locations, lengths = [], [], []
                start = pos
                raw = count = 0
                code = ENCODINGS[enc][i]
                if code == 8:
                    self.assertEqual(col.dictionary_page_offset, pos)
                    h, n = parse(spec.PageHeader, data[pos:pos+256])
                    self.assertEqual(h.type, 2)
                    observed.append((2, h.dictionary_page_header.encoding))
                    body = data[pos+n:pos+n+h.compressed_page_size]
                    self.assertEqual(h.crc & 0xffffffff, zlib.crc32(body))
                    raw += n+h.uncompressed_page_size
                    pos += n+len(body)
                else:
                    self.assertIsNone(col.dictionary_page_offset)
                self.assertEqual(pos, col.data_page_offset)
                for first in range(0, g.num_rows, limit):
                    h, n = parse(spec.PageHeader, data[pos:])
                    p = h.data_page_header_v2
                    self.assertEqual((h.type, p.encoding, p.statistics), (3, code, None))
                    size = n+h.compressed_page_size
                    locations.append((pos, size, first))
                    body = data[pos+n:pos+size]
                    self.assertEqual(h.crc & 0xffffffff, zlib.crc32(body))
                    raw += n+h.uncompressed_page_size
                    pos += size
                    observed.append((3, code))
                    count += p.num_values
                    rows = min(limit, g.num_rows-first)
                    self.assertEqual(p.num_rows, rows)
                    r, d = p.repetition_levels_byte_length, p.definition_levels_byte_length
                    defs = level_stream(body[r:r+d], 3 if i == 8 else 1, p.num_values)
                    column = table[i].slice(base+first, rows)
                    items = (column.cast(pa.int64()) if i == 3 else column).to_pylist()
                    if i == 8:
                        reps = level_stream(body[:r], 2, p.num_values)
                        indexes = range(base+first, base+first+rows)
                        self.assertEqual(list(reps), [v for j in indexes for v in ([0], [0], [0,1], [0,2,1])[j%4]])
                        self.assertEqual(list(defs), [v for j in indexes for v in ([0], [1], [2,3], [5,4,5])[j%4]])
                    else:
                        self.assertEqual(r, 0)
                        self.assertEqual(defs, bytes(v is not None for v in items))
                    self.assertEqual(p.num_nulls, p.num_values-defs.count(5 if i == 8 else 1))
                    if i == 6:
                        lengths.append(sum(len(v.encode()) for v in items if v is not None))
                    if code == 10:
                        values = [v for v in items if v is not None]
                        payload = body[r+d:]
                        if p.is_compressed:
                            payload = pa.Codec("snappy").decompress(payload, h.uncompressed_page_size-r-d, asbytes=True)
                        fmt = "<f" if i == 4 else "<d"
                        self.assertEqual(decode_vectors(payload, fmt, len(values)),
                                         b"".join(struct.pack(fmt, v) for v in values))
                check_page_encodings(col, observed)
                self.assertEqual((col.num_values, col.total_uncompressed_size, col.total_compressed_size),
                                 (count, raw, pos-start))
                group_raw += raw
                if indexed and i in (0, 1, 2, 4, 5, 6, 7, 9):
                    self.assertIsNotNone(chunk.column_index_offset)
                else:
                    self.assertIsNone(chunk.column_index_offset)
                if indexed:
                    offsets = exact(spec.OffsetIndex, region(data, chunk, "offset_index"))
                    self.assertEqual([(x.offset, x.compressed_page_size, x.first_row_index)
                                      for x in offsets.page_locations], locations)
                    self.assertEqual(offsets.unencoded_byte_array_data_bytes, lengths or None)
                else:
                    self.assertIsNone(chunk.offset_index_offset)
            self.assertEqual((g.total_byte_size, g.total_compressed_size), (group_raw, pos-g.file_offset))
            base += g.num_rows
        self.assertEqual(base, table.num_rows)

    def test_physical_v2_multiple_pages(self):
        table = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            src, dst, back = [Path(tmp)/name for name in ("input", "file", "back")]
            pq.write_table(table, src, row_group_size=143, use_deprecated_int96_timestamps=True)
            for enc in ENCODINGS:
                for indexed, limit in [(True, 7), (False, 17)]:
                    with self.subTest(enc=enc, indexed=indexed):
                        run(PQR, "physical-indexed" if indexed else "physical-v2", src, dst, enc, "snappy", str(limit))
                        self.check_multiple(dst, table, enc, limit, indexed)
                        if indexed:
                            run(PQR, "page-index", dst, back)
                            self.assertEqual(back.read_bytes(), expected_indexes(dst.read_bytes()))
                        run(PQR, "physical", dst, back)
                        self.assertTrue(pq.read_table(back).equals(table))
                        if enc != "alp":
                            self.assertTrue(pq.read_table(dst, page_checksum_verification=True).equals(table))

    def test_physical_v2_null_pages(self):
        # The dictionary and split encodings still apply to pages without any dense values.
        table = fixture().slice(0, 20)
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp)/"input", Path(tmp)/"file"
            pq.write_table(table, src, use_deprecated_int96_timestamps=True)
            for enc in ("dict", "split", "delta", "length"):
                with self.subTest(enc=enc):
                    run(PQR, "physical-indexed", src, dst, enc, "snappy", "1")
                    self.check_multiple(dst, table, enc, 1, True)
                    self.assertTrue(pq.read_table(dst, page_checksum_verification=True).equals(table))

    def test_physical_v2_binary_rows(self):
        # Keep one long list intact. Reset delta prefixes even when consecutive
        # pages start with bytes identical to the previous page's last value.
        shared = b"\0" + b"long-prefix" * 600 + b"\xff"
        long_list = [None if i%11 == 0 else i.to_bytes(2, "little") for i in range(3001)]
        rows = [None, [], [None], [b"", shared], [shared, shared+b"x"], long_list,
                [shared+b"x", shared], [], None, [b"", None], [b"\xff"]]
        table = pa.table({"lists": pa.array(rows, pa.list_(pa.binary())),
                          "length": pa.array([len(r) if r is not None else None for r in rows], pa.int32())})
        with tempfile.TemporaryDirectory() as tmp:
            src, dst, back = [Path(tmp)/f for f in ("in", "file", "back")]
            pq.write_table(table, src, data_page_size=1024)
            for enc in ("plain", "dict", "delta", "length"):
                with self.subTest(encoding=enc):
                    run(PQR, "physical-indexed", src, dst, enc, "snappy", "2")
                    data = dst.read_bytes()
                    group, = footer(data).row_groups
                    binary, lengths = group.columns
                    offsets = exact(spec.OffsetIndex, region(data, binary, "offset_index"))
                    self.assertEqual([p.first_row_index for p in offsets.page_locations], list(range(0, len(rows), 2)))
                    self.assertEqual(offsets.unencoded_byte_array_data_bytes, [
                        sum(len(v) for r in rows[i:i+2] if r for v in r if v is not None)
                        for i in range(0, len(rows), 2)])
                    bounds = exact(spec.ColumnIndex, region(data, binary, "column_index"))
                    for j, location in enumerate(offsets.page_locations):
                        h, _ = parse(spec.PageHeader, data[location.offset:])
                        page = h.data_page_header_v2
                        part = rows[location.first_row_index:location.first_row_index+2]
                        self.assertEqual(page.num_rows, len(part))
                        self.assertEqual(page.num_values, sum(len(r) if r else 1 for r in part))
                        dense = [v for r in part if r for v in r if v is not None]
                        self.assertEqual(bounds.null_counts[j], page.num_values-len(dense))
                        self.assertEqual(bounds.null_pages[j], not dense)
                        self.assertEqual(bounds.min_values[j], min(dense, default=b""))
                        self.assertEqual(bounds.max_values[j], max(dense, default=b""))
                    fixed = exact(spec.OffsetIndex, region(data, lengths, "offset_index"))
                    self.assertIsNone(fixed.unencoded_byte_array_data_bytes)
                    self.assertEqual([p.first_row_index for p in fixed.page_locations], list(range(0, len(rows), 2)))
                    run(PQR, "physical", dst, back)
                    for path in (dst, back):
                        self.assertTrue(pq.read_table(path, page_checksum_verification=True).equals(table))

    def test_physical_v2_signed_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp)/"input", Path(tmp)/"file"
            page = 13
            ascending = [None if 13 <= i < 26 or i % 7 == 2 else (i//page)*100+i%page-200 for i in range(59)]
            descending = [None if v is None else -v for v in ascending]
            required = [-(2**63), 2**63-1] + list(range(57))
            schema = pa.schema([pa.field("i", pa.int32()), pa.field("l", pa.int64()),
                                pa.field("r", pa.int64(), nullable=False), pa.field("u", pa.uint32())])
            table = pa.Table.from_arrays([ascending, descending, required, list(range(59))], schema=schema)
            pq.write_table(table, src, write_statistics=False)
            for enc in ("plain", "dict", "delta", "split"):
                with self.subTest(enc=enc):
                    run(PQR, "physical-indexed", src, dst, enc, "snappy", str(page))
                    data = dst.read_bytes()
                    group, = footer(data).row_groups
                    self.assertIsNone(group.columns[3].column_index_offset)
                    for i, values in enumerate([ascending, descending, required]):
                        chunk = group.columns[i]
                        idx = exact(spec.ColumnIndex, region(data, chunk, "column_index"))
                        self.assertEqual(idx.boundary_order, (1, 2, 0)[i])
                        ns = []
                        ds = []
                        for j, first in enumerate(range(0, len(values), page)):
                            part = values[first:first+page]
                            dense = [v for v in part if v is not None]
                            ns.append(len(part))
                            if i != 2:
                                ds.append(part.count(None))
                            ds.append(len(dense))
                            self.assertEqual(idx.null_counts[j], part.count(None))
                            self.assertEqual(idx.null_pages[j], not dense)
                            for op, bounds in ((min, idx.min_values), (max, idx.max_values)):
                                expected = op(dense).to_bytes(4 if i == 0 else 8, "little", signed=True) if dense else b""
                                self.assertEqual(bounds[j], expected)
                        self.assertEqual(idx.repetition_level_histograms, ns)
                        self.assertEqual(idx.definition_level_histograms, ds)
                    self.assertEqual(scan(dst, 0, 7, 7), (1, 4, [(33, 7)]))
                    self.assertEqual(scan(dst, 1, -7, -7), (1, 4, [(33, -7)]))
                    self.assertEqual(scan(dst, 0, -100, -90), (0, 5, []))
                    self.assertTrue(pq.read_table(dst, page_checksum_verification=True).equals(table))
            # Without ColumnOrder the same signed values cannot drive page pruning.
            data = src.read_bytes()
            meta = footer(data)
            meta.column_orders = None
            src.write_bytes(replace_footer(data, meta))
            run(PQR, "physical-indexed", src, dst, "plain", "none", str(page))
            for c in footer(dst.read_bytes()).row_groups[0].columns:
                self.assertIsNone(c.column_index_offset)
                self.assertIsNotNone(c.offset_index_offset)
            self.assertEqual(scan(dst, 0, 7, 7), (5, 0, [(33, 7)]))

    def test_physical_v2_byte_bounds(self):
        raw = [None, None, b"", None, b"\xff", b"\x7f", b"a\0", b"a", b"\0"]
        fixed = [None if v is None else v.ljust(3, b"\xff") for v in raw]
        flags = [None if v is None else bool(i % 3) for i, v in enumerate(raw)]
        table = pa.table({"b": flags, "raw": raw, "fixed": pa.array(fixed, pa.binary(3)),
                          "decimal": pa.array(range(-4, 5), pa.decimal128(9))})
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp)/"input", Path(tmp)/"file"
            pq.write_table(table, src, write_statistics=False)
            for enc in ("plain", "dict", "split", "delta", "length"):
                with self.subTest(enc=enc):
                    run(PQR, "physical-indexed", src, dst, enc, "snappy", "2")
                    data = dst.read_bytes()
                    group, = footer(data).row_groups
                    self.assertIsNone(group.columns[3].column_index_offset)
                    for c, items in zip(group.columns, (flags, raw, fixed)):
                        idx = exact(spec.ColumnIndex, region(data, c, "column_index"))
                        self.assertEqual(idx.boundary_order, 0)
                        self.assertIsNone(idx.nan_counts)
                        for j, start in enumerate(range(0, len(raw), 2)):
                            part = items[start:start+2]
                            dense = [bytes([v]) if isinstance(v, bool) else v for v in part if v is not None]
                            self.assertEqual(idx.null_counts[j], part.count(None))
                            self.assertEqual(idx.null_pages[j], not dense)
                            self.assertEqual(idx.min_values[j], min(dense, default=b""))
                            self.assertEqual(idx.max_values[j], max(dense, default=b""))
                    self.assertTrue(pq.read_table(dst, page_checksum_verification=True).equals(table))

    def test_physical_v2_float_bounds(self):
        nan, inf = float("nan"), float("inf")
        values = [None]*3 + [0., nan, None, -0., -0., nan, -inf, inf, nan, -3., -1., -2., 2., 1.]
        formats = [(pa.float16(), "<e"), (pa.float32(), "<f"), (pa.float64(), "<d")]
        table = pa.table({f"{fmt}{skip}": pa.array(values + ([nan, nan, None, nan] if skip else [None]*4), t)
                          for skip in (False, True) for t, fmt in formats})
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp)/"input", Path(tmp)/"file"
            pq.write_table(table, src, write_statistics=False)
            for enc in ("plain", "dict", "split"):
                with self.subTest(enc=enc):
                    run(PQR, "physical-indexed", src, dst, enc, "snappy", "3")
                    data = dst.read_bytes()
                    group, = footer(data).row_groups
                    for c in group.columns[3:]:
                        self.assertIsNone(c.column_index_offset)
                        self.assertIsNotNone(c.offset_index_offset)
                    for c, (_, fmt) in zip(group.columns, formats):
                        idx = exact(spec.ColumnIndex, region(data, c, "column_index"))
                        self.assertEqual(idx.boundary_order, 0)
                        self.assertEqual(idx.nan_counts, [0, 1, 1, 1, 0, 0, 0])
                        self.assertEqual(idx.null_pages, [True, False, False, False, False, False, True])
                        self.assertEqual(idx.null_counts, [3, 1, 0, 0, 0, 1, 3])
                        for actual, bounds in [(idx.min_values, [-0., -0., -inf, -3., 1.]),
                                               (idx.max_values, [0., 0., inf, -1., 2.])]:
                            self.assertEqual(actual, [b""] + [struct.pack(fmt, v) for v in bounds] + [b""])

    def test_physical_v2_bound_orders(self):
        uuids = [bytes([k])*16 for k in (255, 0, 128, 127)]
        table = pa.table({"uuid": pa.array(uuids, pa.uuid()), "json": pa.array(["9", "10", "2", "1"], pa.json_()),
                          "utf8": ["車", "z", "", "a"], "double": [-0., 1., -1., float("nan")]})
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp)/"input", Path(tmp)/"file"
            pq.write_table(table, src, write_statistics=False)
            data = src.read_bytes()
            meta = footer(data)
            meta.column_orders[-1] = spec.ColumnOrder(IEEE_754_TOTAL_ORDER=spec.IEEE754TotalOrder())
            for ordered in (True, False):
                if not ordered:
                    meta.column_orders = None
                src.write_bytes(replace_footer(data, meta))
                run(PQR, "physical-indexed", src, dst, "plain", "none", "2")
                result = dst.read_bytes()
                group, = footer(result).row_groups
                for c in group.columns:
                    self.assertIsNotNone(c.offset_index_offset)
                    if not ordered:
                        self.assertIsNone(c.column_index_offset)
                self.assertIsNone(group.columns[-1].column_index_offset)
                if ordered:
                    for c, values in zip(group.columns, [uuids, [b"9", b"10", b"2", b"1"],
                                                         ["車".encode(), b"z", b"", b"a"]]):
                        idx = exact(spec.ColumnIndex, region(result, c, "column_index"))
                        self.assertEqual(idx.min_values, [min(values[:2]), min(values[2:])])
                        self.assertEqual(idx.max_values, [max(values[:2]), max(values[2:])])
