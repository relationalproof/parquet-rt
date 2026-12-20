"""Compact LIST<INT64> levels, typed arrow-rs and PyArrow interoperability."""
from array import array
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest
import zlib

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import check_page_encodings, exact, footer, level_stream, pack, parse, replace_footer, spec
from conformance import list_index
from conformance.test_matrix import PQR, RS, run
from conformance.test_page_index import modify, region
from conformance.test_scan import scan


def transport(rows):
    reps, defs, values = array("h"), array("h"), array("q")
    for row in rows:
        if not row:
            reps.append(0)
            defs.append(int(row is not None))
        else:
            for i, v in enumerate(row):
                reps.append(int(i != 0))
                defs.append(2 + (v is not None))
                if v is not None:
                    values.append(v)
    return struct.pack("<Q", len(reps)) + reps.tobytes() + defs.tobytes() + values.tobytes()


def layout(data, rows, group, page, enc, codec, v2=False, *, prefix=None, indexed=False):
    codes = {"plain": 0, "dict": 8, "delta": 5, "split": 9}
    meta = footer(data)
    if (meta.num_rows, len(meta.row_groups)) != (len(rows), (len(rows)+group-1)//group) or enc not in codes:
        raise ValueError("unexpected LIST dimensions or encoding")
    if ([(s.name, s.repetition_type) for s in meta.schema[1:]] != [("c0", 1), ("list", 2), ("element", 1)]
            or meta.schema[1].logicalType.LIST is None or meta.schema[-1].type != spec.Type.INT64):
        raise ValueError("unexpected LIST schema")
    if indexed and (not v2 or not meta.column_orders or meta.column_orders[0].TYPE_ORDER is None):
        raise ValueError("expected V2 with TYPE_ORDER")
    ranges = []
    pos, compressed = 4, 0
    for i, rg in enumerate(meta.row_groups):
        part = rows[i*group:(i+1)*group]
        chunk, = rg.columns
        col = chunk.meta_data
        if ((rg.num_rows, col.codec) != (len(part), int(codec == "snappy"))
                or col.path_in_schema != ["c0", "list", "element"]
                or (col.statistics is not None) != indexed or (chunk.offset_index_offset is not None) != indexed
                or (chunk.column_index_offset is not None) != indexed):
            raise ValueError("unexpected LIST column")
        start, raw, levels = pos, 0, 0
        observed, locations = [], []
        if enc == "dict":
            h, n = parse(spec.PageHeader, data[pos:pos+256])
            limit = len(part) if prefix is None else page*prefix[0]
            keys = {v for row in part[:limit] if row for v in row if v is not None}
            if prefix is not None and (not 0 < limit < len(part) or len(keys) != prefix[1]):
                raise ValueError("unexpected LIST dictionary prefix")
            if (col.dictionary_page_offset != pos or h.type != 2 or h.crc is not None
                    or h.dictionary_page_header.encoding != 0 or h.dictionary_page_header.num_values != len(keys)
                    or h.uncompressed_page_size != 8*len(keys)):
                raise ValueError("unexpected LIST dictionary")
            observed.append((h.type, h.dictionary_page_header.encoding))
            pos += n + h.compressed_page_size
            raw += n + h.uncompressed_page_size
        elif col.dictionary_page_offset is not None:
            raise ValueError("unexpected dictionary in PLAIN LIST")
        if col.data_page_offset != pos:
            raise ValueError("unexpected LIST data offset")
        for j in range(0, len(part), page):
            batch = part[j:j+page]
            count = sum(len(r) if r else 1 for r in batch)
            page_enc = "plain" if prefix is not None and j >= page*prefix[0] else enc
            h, n = parse(spec.PageHeader, data[pos:pos+256])
            locations.append((pos, n + h.compressed_page_size, j))
            p = h.data_page_header_v2 if v2 else h.data_page_header
            if p is None or (h.type, h.crc, p.num_values, p.encoding, p.statistics) != (
                    3 if v2 else 0, None, count, codes[page_enc], None):
                raise ValueError("unexpected LIST page")
            observed.append((h.type, p.encoding))
            body = data[pos+n:pos+n+h.compressed_page_size]
            if v2:
                present = sum(v is not None for r in batch if r for v in r)
                levels_size = p.repetition_levels_byte_length + p.definition_levels_byte_length
                # The optional field defaults to true in parquet.thrift.
                packed = p.is_compressed is not False
                if (p.num_rows != len(batch) or p.num_nulls != count-present
                        or min(p.repetition_levels_byte_length, p.definition_levels_byte_length) <= 0
                        or levels_size > min(h.compressed_page_size, h.uncompressed_page_size)
                        or (codec == "none" and packed)
                        or (not packed and h.compressed_page_size != h.uncompressed_page_size)):
                    raise ValueError("unexpected V2 LIST counts or compression")
                rep = body[:p.repetition_levels_byte_length]
                definition = body[len(rep):levels_size]
                values = body[levels_size:]
                raw_size = h.uncompressed_page_size - levels_size
                if packed:
                    values = pa.Codec(codec).decompress(values, raw_size, asbytes=True)
                    compressed += 1
                if len(values) != raw_size or (page_enc in ("plain", "split") and raw_size != 8*present):
                    raise ValueError("unexpected V2 LIST value length")
                if enc == "delta" and present and values[:3] != b"\x80\x02\x04":
                    raise ValueError("expected 256 deltas per block in four miniblocks")
            else:
                if (p.definition_level_encoding, p.repetition_level_encoding) != (3, 3):
                    raise ValueError("unexpected LIST level encoding")
                if codec == "snappy":
                    body = pa.Codec(codec).decompress(body, h.uncompressed_page_size, asbytes=True)
                    compressed += 1
                rlen = int.from_bytes(body[:4], "little")
                rep = body[4:4+rlen]
                dlen = int.from_bytes(body[4+rlen:8+rlen], "little")
                definition = body[8+rlen:8+rlen+dlen]
            if page < group:
                # Page position counts alone cannot distinguish different
                # row boundaries or different placements of null elements.
                expected = transport(batch)
                if (level_stream(rep, 1, count) != expected[8:8+2*count:2]
                        or level_stream(definition, 2, count) != expected[8+2*count:8+4*count:2]):
                    raise ValueError("unexpected LIST page levels")
            pos += n + h.compressed_page_size
            raw += n + h.uncompressed_page_size
            levels += count
        check_page_encodings(col, observed)
        if indexed:
            list_index.check(data, chunk, part, page, locations)
            ranges.extend([(chunk.column_index_offset, chunk.column_index_length),
                           (chunk.offset_index_offset, chunk.offset_index_length)])
        if (pos-start, raw, raw, levels) != (col.total_compressed_size, col.total_uncompressed_size,
                                             rg.total_byte_size, col.num_values):
            raise ValueError("unexpected LIST chunk size")
    for start, size in sorted(ranges):
        if pos != start or size <= 0:
            raise ValueError("unexpected LIST index extent")
        pos += size
    if pos != len(data)-8-int.from_bytes(data[-8:-4], "little"):
        raise ValueError("unexpected trailing LIST bytes")
    return compressed


class Lists(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src, self.dst, self.out = [Path(tmp.name) / f for f in ("src", "file", "out")]

    def test_list_index_interop(self):
        rows = [None, [], [None], [-2**63, -5], [-1, -1], None, [7], [7, None, 7], [8],
                [2**63-1], [10], [None, 11], [], [9], [8, 5], [-10, 0], None]
        self.src.write_bytes(transport(rows))
        for enc in ("plain", "delta", "dict", "split"):
            for codec in ("none", "snappy"):
                for writer in (PQR, RS):
                    with self.subTest(enc=enc, codec=codec, writer=writer):
                        args = (9, 3, enc, codec)
                        run(writer, "list-reuse-v2-indexed-write", self.src, self.dst, "2", *map(str, args))
                        layout(self.dst.read_bytes(), rows, *args, v2=True, indexed=True)
                        self.assertEqual(pq.read_table(self.dst)[0].to_pylist(), rows)
                        # The page spanning 5–9 is also read but has no 7.
                        self.assertEqual(scan(self.dst, 0, 7, 7), (2, 4, [(6, 7), (7, 7), (7, 7)]))
                        for reader in (PQR, RS):
                            run(reader, "list-read", self.dst, self.out, "1")
                            self.assertEqual(self.out.read_bytes(), self.src.read_bytes())

    def test_list_index_crc(self):
        rows = [None, [], [None], [None, None], [7], [8, 7], [9], [11]]
        self.src.write_bytes(transport(rows))
        run(PQR, "list-v2-indexed-crc-write", self.src, self.dst, "1", "4", "2", "dict", "snappy")
        self.assertEqual(pq.read_table(self.dst, page_checksum_verification=True)[0].to_pylist(), rows)
        data = bytearray(self.dst.read_bytes())
        groups = footer(data).row_groups
        self.assertIsNone(groups[0].columns[0].meta_data.dictionary_page_offset)
        self.assertEqual(scan(self.dst, 0, 7, 7), (1, 3, [(4, 7), (5, 7)]))
        data[groups[1].columns[0].meta_data.data_page_offset-1] ^= 1
        self.dst.write_bytes(data)
        self.assertEqual(scan(self.dst, 0, -1, -1), (0, 4, []))
        with self.assertRaisesRegex(ValueError, "checksum"):
            scan(self.dst, 0, 7, 7)

    def test_list_index_fallback(self):
        rows = [list(range(65536)), [65536, None], [3, 3]]
        self.src.write_bytes(transport(rows))
        run(PQR, "list-v2-indexed-write", self.src, self.dst, "1", "3", "1", "dict", "none")
        layout(self.dst.read_bytes(), rows, 3, 1, "dict", "none", v2=True, prefix=(1, 65536), indexed=True)
        self.assertEqual(scan(self.dst, 0, 3, 3), (2, 1, [(0, 3), (2, 3), (2, 3)]))
        self.assertEqual(pq.read_table(self.dst)[0].to_pylist(), rows)

    def test_list_index_order(self):
        # Compare minima and maxima separately and ignore all-null pages.
        for rows, order in (([[1, 8], [], [3, 10]], 1), ([[9, 4], None, [8, 1]], 2),
                            ([[0, 7], [None], [1, 6]], 0), ([None, [], [None, None]], 0)):
            self.src.write_bytes(transport(rows))
            args = (3, 1, "plain", "none")
            run(PQR, "list-v2-indexed-write", self.src, self.dst, "1", *map(str, args))
            data = self.dst.read_bytes()
            chunk = footer(data).row_groups[0].columns[0]
            self.assertEqual(exact(spec.ColumnIndex, region(data, chunk, "column_index")).boundary_order, order)
            layout(data, rows, *args, v2=True, indexed=True)
            for name, edit, error in (
                    ("offset_index", lambda x: setattr(x.page_locations[1], "first_row_index", 2), "locations"),
                    ("column_index", lambda x: x.definition_level_histograms.__setitem__(0, 99), "column index")):
                with self.assertRaisesRegex(ValueError, error):
                    layout(modify(data, name, edit), rows, *args, v2=True, indexed=True)

    def test_list_interop(self):
        for rows in [[], [None, [], [None, None]], [None, [], [None], [0, None, -1, 2**63-1],
                     [-2**63], [], [7]*1001, [None, 8], [1]]]:
            self.src.write_bytes(transport(rows))
            for codec in ("none", "snappy"):
                for writer, page in [(PQR, 4), (PQR, 2), (RS, 4)]:
                    args = 4, page, "plain", codec
                    run(writer, "list-reuse-write", self.src, self.dst, "2", *map(str, args))
                    layout(self.dst.read_bytes(), rows, *args)
                    self.assertEqual(pq.read_table(self.dst).column(0).to_pylist(), rows)
                    for reader in (PQR, RS):
                        run(reader, "list-reuse-read", self.dst, self.out, "2")
                        self.assertEqual(self.src.read_bytes(), self.out.read_bytes())

    def test_list_dictionary(self):
        rows = [[-2**63, 7, None], [7], [], None, [None], [1, 1, 1],
                [2**63-1], [None], [3, 5]*301, [i for i in range(257)]]
        self.src.write_bytes(transport(rows))
        for codec in ("none", "snappy"):
            for writer, page in [(PQR, 2), (PQR, 5), (RS, 5)]:
                args = 5, page, "dict", codec
                run(writer, "list-reuse-write", self.src, self.dst, "2", *map(str, args))
                layout(self.dst.read_bytes(), rows, *args)
                self.assertEqual(pq.read_table(self.dst).column(0).to_pylist(), rows)
                for reader in (PQR, RS):
                    run(reader, "list-reuse-read", self.dst, self.out, "2")
                    self.assertEqual(self.src.read_bytes(), self.out.read_bytes())

    def test_list_dictionary_fallback(self):
        rows = [None, [], [None], list(range(65537)), [42], [42]]
        self.src.write_bytes(transport(rows))
        run(PQR, "list-write", self.src, self.dst, "1", "2", "1", "dict", "snappy")
        groups = footer(self.dst.read_bytes()).row_groups
        self.assertEqual([g.columns[0].meta_data.dictionary_page_offset is not None for g in groups],
                         [False, False, True])
        self.assertEqual(pq.read_table(self.dst).column(0).to_pylist(), rows)
        for reader in (PQR, RS):
            run(reader, "list-read", self.dst, self.out, "1")
            self.assertEqual(self.src.read_bytes(), self.out.read_bytes())

    def test_list_dictionary_prefix(self):
        from conformance.test_details import details

        # Page two has no values. Page three exceeds the limit inside
        # one list. Page four only uses old keys but must stay PLAIN.
        rows = [[7, None, 8], [], None, [None], list(range(65537)), [7, None], [], [8], [4], [None]]
        self.src.write_bytes(transport(rows))
        for cmd, v2, crc in (("list-write", False, False), ("list-v2-write", True, True),
                             ("list-v2-nocrc-write", True, False)):
            for codec in ("none", "snappy"):
                with self.subTest(cmd=cmd, codec=codec):
                    run(PQR, cmd, self.src, self.dst, "2", "8", "2", "dict", codec)
                    data = self.dst.read_bytes()
                    meta = footer(data)
                    run(PQR, "details", self.dst, self.out)
                    self.assertEqual(self.out.read_bytes(), details(meta))
                    groups = meta.row_groups
                    self.assertEqual([g.num_rows for g in groups], [8, 2])
                    for rg, keys, codes, counts in zip(groups, ([7, 8], [4]), ([8, 8, 0, 0], [8]),
                                                       ([4, 2, 65539, 2], [2]), strict=True):
                        col = rg.columns[0].meta_data
                        self.assertEqual(set(col.encodings), {0, 3, 8})
                        check_page_encodings(col, [(2, 0), *((3 if v2 else 0, code) for code in codes)])
                        pos = col.dictionary_page_offset
                        raw = 0
                        for i, code in enumerate([None, *codes]):
                            h, n = parse(spec.PageHeader, data[pos:pos+256])
                            body = data[pos+n:pos+n+h.compressed_page_size]
                            if crc:
                                self.assertEqual(h.crc & 0xffffffff, zlib.crc32(body))
                            else:
                                self.assertIsNone(h.crc)
                            if i == 0:
                                self.assertEqual((h.type, h.dictionary_page_header.num_values), (2, len(keys)))
                                if codec == "snappy":
                                    body = pa.Codec(codec).decompress(body, h.uncompressed_page_size, asbytes=True)
                                self.assertEqual(body, struct.pack(f"<{len(keys)}q", *keys))
                            else:
                                if i == 1:
                                    self.assertEqual(pos, col.data_page_offset)
                                p = h.data_page_header_v2 if v2 else h.data_page_header
                                self.assertEqual((h.type, p.encoding, p.num_values), (3 if v2 else 0, code, counts[i-1]))
                                if v2:
                                    self.assertEqual(p.num_rows, 2)
                            pos += n+h.compressed_page_size
                            raw += n+h.uncompressed_page_size
                        self.assertEqual((pos-col.dictionary_page_offset, raw, raw),
                                         (col.total_compressed_size, col.total_uncompressed_size, rg.total_byte_size))
                    self.assertEqual(pq.read_table(self.dst, page_checksum_verification=True).column(0).to_pylist(), rows)
                    for reader in (PQR, RS):
                        run(reader, "list-reuse-read", self.dst, self.out, "2")
                        self.assertEqual(self.out.read_bytes(), self.src.read_bytes())

    def test_list_encoded_reads(self):
        rows = [None, [], [None], [1, None, 4], [-3]*510, [None, -4]]*27
        table = pa.table({"events": pa.array(rows, pa.list_(pa.int64()))})
        for ver in ("1.0", "2.0"):
            for enc in (None, "PLAIN", "DELTA_BINARY_PACKED", "BYTE_STREAM_SPLIT"):
                pq.write_table(table, self.dst, data_page_version=ver, column_encoding=enc,
                               row_group_size=21, data_page_size=512, write_batch_size=64,
                               use_dictionary=enc is None, write_page_checksum=True)
                run(PQR, "list-read", self.dst, self.out, "1")
                self.assertEqual(self.out.read_bytes(), transport(rows))

    def test_list_bit_packed_levels(self):
        rows = [None, [], [None, 4], [1, 2, 3], [0, None, -7]]
        table = pa.table({"c": pa.array(rows, pa.list_(pa.int64()))})
        pq.write_table(table, self.src, store_schema=False)
        run(PQR, "physical-legacy-levels", self.src, self.dst)
        h, _ = parse(spec.PageHeader, self.dst.read_bytes()[4:])
        page = h.data_page_header
        self.assertEqual((page.definition_level_encoding, page.repetition_level_encoding), (4, 4))
        run(PQR, "list-read", self.dst, self.out, "1")
        self.assertEqual(self.out.read_bytes(), transport(rows))

    def test_list_invalid_levels(self):
        def reject():
            p = subprocess.run([PQR, "list-read", self.dst, self.out, "1"], capture_output=True, timeout=5)
            self.assertEqual(p.returncode, 1)
            self.assertFalse(self.out.exists())
        for typ in (pa.int64(), pa.list_(pa.uint64()), pa.list_(pa.int32())):
            pq.write_table(pa.table({"c": pa.array([], typ)}), self.dst)
            reject()
        self.src.write_bytes(transport([[], [None, 3], None]))
        run(PQR, "list-write", self.src, self.dst, "1", "4", "4", "plain", "none")
        data = bytearray(self.dst.read_bytes())
        _, n = parse(spec.PageHeader, data[4:])
        # Force continuation of an empty list without changing the value count.
        data[4+n+5] |= 2
        self.dst.write_bytes(data)
        reject()

    def test_list_page_continuation(self):
        self.src.write_bytes(transport([[3], [4]]))
        run(PQR, "list-write", self.src, self.dst, "1", "2", "1", "plain", "none")
        data = bytearray(self.dst.read_bytes())
        meta = footer(data)
        h, n = parse(spec.PageHeader, data[4:])
        page = 4 + n + h.compressed_page_size
        _, n = parse(spec.PageHeader, data[page:])
        # Turn row 2 into the second item in row 1, across V1 page boundaries.
        data[page+n+5] = 1
        meta.num_rows = meta.row_groups[0].num_rows = 1
        self.dst.write_bytes(replace_footer(data, meta))
        run(PQR, "list-read", self.dst, self.out, "1")
        self.assertEqual(self.out.read_bytes(), transport([[3, 4]]))
        self.assertEqual(scan(self.dst, 0, 3, 4), (2, 0, [(0, 3), (0, 4)]))
        # An empty V1 page with no level prefixes must leave the current
        # list open and preserve the previous definition level.
        h.data_page_header.num_values = 0
        h.compressed_page_size = h.uncompressed_page_size = 0
        empty = pack(h)
        extra = footer(replace_footer(data, meta))
        group = extra.row_groups[0]
        col = group.columns[0].meta_data
        col.total_compressed_size += len(empty)
        col.total_uncompressed_size += len(empty)
        group.total_byte_size += len(empty)
        self.dst.write_bytes(replace_footer(data[:page] + empty + data[page:], extra))
        run(PQR, "list-read", self.dst, self.out, "1")
        self.assertEqual(self.out.read_bytes(), transport([[3, 4]]))
        self.assertEqual(scan(self.dst, 0, 3, 4), (2, 0, [(0, 3), (0, 4)]))
        # Corrupt the second two-bit stream only, preserving the page length.
        for run_header, bits in [(0, 3), (2, 4), (5, 3), (4, 3)]:
            data[page+n+10:page+n+12] = bytes([run_header, bits])
            self.dst.write_bytes(replace_footer(data, meta))
            bad = subprocess.run([PQR, "list-read", self.dst, self.out, "1"], capture_output=True)
            self.assertEqual(bad.returncode, 1)

    def test_list_v2_counts(self):
        table = pa.table({"c": pa.array([[3, None], [], None], pa.list_(pa.int64()))})
        pq.write_table(table, self.dst, use_dictionary=False, data_page_version="2.0")
        data = self.dst.read_bytes()
        for field in ("num_rows", "num_nulls"):
            h, n = parse(spec.PageHeader, data[4:])
            setattr(h.data_page_header_v2, field, 2)
            header = pack(h)
            self.assertEqual(len(header), n)
            self.dst.write_bytes(data[:4] + header + data[4+n:])
            bad = subprocess.run([PQR, "list-read", self.dst, self.out, "1"], capture_output=True)
            self.assertEqual(bad.returncode, 1)
            self.assertIn(b"wrong LIST V2 counts", bad.stderr)

    def test_list_padding(self):
        # Every possible packed tail in both streams, followed by more pages.
        rows = [[None if j % 3 == 0 else j for j in range(i)] for i in range(1, 17)]
        self.src.write_bytes(transport(rows))
        run(PQR, "list-write", self.src, self.dst, "1", "8", "1", "plain", "none")
        run(PQR, "list-reuse-read", self.dst, self.out, "3")
        self.assertEqual(self.out.read_bytes(), self.src.read_bytes())

    def test_list_required_and_legacy(self):
        for outer in (False, True):
            for item in (False, True):
                rows = [[], [1, 2], [3]] + ([None] if outer else []) + ([[None, -4]] if item else [])
                typ = pa.list_(pa.field("element", pa.int64(), nullable=item))
                schema = pa.schema([pa.field("c", typ, nullable=outer)])
                table = pa.Table.from_arrays([pa.array(rows, typ)], schema=schema)
                for ver in ("1.0", "2.0"):
                    pq.write_table(table, self.dst, store_schema=False, data_page_version=ver)
                    data = self.dst.read_bytes()
                    meta = footer(data)
                    col = meta.row_groups[0].columns[0].meta_data
                    self.assertEqual(pq.read_table(self.dst).column(0).to_pylist(), rows)

                    def check():
                        self.dst.write_bytes(replace_footer(data, meta))
                        run(PQR, "list-read", self.dst, self.out, "1")
                        self.assertEqual(self.out.read_bytes(), transport(rows))
                        self.assertEqual(scan(self.dst, 0, 1, 3)[2], [(1, 1), (1, 2), (2, 3)])

                    check()
                    for label in ("array", "c_tuple"):
                        col.path_in_schema[1] = meta.schema[2].name = label
                        self.dst.write_bytes(replace_footer(data, meta))
                        bad = subprocess.run([PQR, "list-read", self.dst, self.out, "1"], capture_output=True)
                        self.assertEqual(bad.returncode, 1)
                        self.assertIn(b"expected LIST", bad.stderr)
                    col.path_in_schema[1] = meta.schema[2].name = "other"
                    check()
                    if item:
                        continue
                    # A required element adds no levels. Removing its wrapper
                    # preserves the byte streams of a two-level LIST.
                    meta.schema.pop(2)
                    col.path_in_schema.pop(1)
                    meta.schema[-1].repetition_type = 2
                    check()
                    if not outer:
                        meta.schema.pop(1)
                        col.path_in_schema.pop(0)
                        check()

    def test_list_dimension_bounds(self):
        self.src.write_bytes(transport([[1], [2], [3]]))
        run(PQR, "list-write", self.src, self.dst, "1", "1", "1", "plain", "none")
        data = self.dst.read_bytes()
        for counts in [(0, 2, 1), (33554432, 33554432, 1), (2**63-1, 2**63-1, 5)]:
            meta = footer(data)
            for rg, n in zip(meta.row_groups, counts, strict=True):
                rg.columns[0].meta_data.num_values = n
            self.dst.write_bytes(replace_footer(data, meta))
            bad = subprocess.run([PQR, "list-read", self.dst, self.out, "1"], capture_output=True, timeout=5)
            self.assertEqual(bad.returncode, 1)
            self.assertIn(b"invalid LIST dimensions", bad.stderr)
            self.assertFalse(self.out.exists())

    def test_list_value_encodings(self):
        rows = [None, [], [None], [-2**63, 2**63-1, 0], list(range(140)),
                [None], [5]*301, [None, -7], [2, 3, 2], [], [None], [1]]
        self.src.write_bytes(transport(rows))
        for version in ("list-reuse-write", "list-reuse-v2-write"):
            for enc in ("plain", "dict", "delta", "split"):
                for codec in ("none", "snappy"):
                    with self.subTest(version=version, encoding=enc, codec=codec):
                        run(PQR, version, self.src, self.dst, "2", "6", "3", enc, codec)
                        self.assertEqual(pq.read_table(self.dst, page_checksum_verification=True).column(0).to_pylist(), rows)
                        for reader in (PQR, RS):
                            run(reader, "list-read", self.dst, self.out, "1")
                            self.assertEqual(self.src.read_bytes(), self.out.read_bytes())

    def test_list_v2_wire(self):
        rows = [None, [], [None], [3, 7, 8, None]*1024, [1, -5], [2**63-1]]
        self.src.write_bytes(transport(rows))
        for enc, code in (("plain", 0), ("dict", 8), ("delta", 5), ("split", 9)):
            run(PQR, "list-v2-write", self.src, self.dst, "1", "6", "3", enc, "snappy")
            data = self.dst.read_bytes()
            rg, = footer(data).row_groups
            col = rg.columns[0].meta_data
            pos, raw = 4, 0
            self.assertEqual(set(col.encodings), {0, 3, 8} if code == 8 else {3, code})
            for part in ([None] if code == 8 else []) + [rows[:3], rows[3:]]:
                h, n = parse(spec.PageHeader, data[pos:pos+256])
                body = data[pos+n:pos+n+h.compressed_page_size]
                self.assertEqual(zlib.crc32(body), h.crc & 0xffffffff)
                if part is None:
                    self.assertEqual((h.type, col.dictionary_page_offset), (2, pos))
                else:
                    if part == rows[:3]:
                        self.assertEqual(col.data_page_offset, pos)
                    p = h.data_page_header_v2
                    count = sum(len(r) if r else 1 for r in part)
                    present = sum(v is not None for r in part if r for v in r)
                    self.assertEqual((h.type, p.encoding, p.num_rows, p.num_values, p.num_nulls),
                                     (3, code, len(part), count, count-present))
                    rep = p.repetition_levels_byte_length
                    end = rep + p.definition_levels_byte_length
                    self.assertTrue(0 < rep < end <= len(body))
                    if not present:
                        self.assertFalse(p.is_compressed)
                        self.assertEqual(h.uncompressed_page_size, len(body))
                    if p.is_compressed:
                        self.assertLess(len(body), h.uncompressed_page_size)
                        values = pa.Codec("snappy").decompress(body[end:], h.uncompressed_page_size-end, asbytes=True)
                    else:
                        values = body[end:]
                    if enc == "plain":
                        self.assertEqual(p.is_compressed, bool(present))
                        self.assertEqual(values, transport(part)[8+count*4:])
                pos += n + len(body)
                raw += n + h.uncompressed_page_size
            self.assertEqual((pos-4, raw, raw), (col.total_compressed_size, col.total_uncompressed_size, rg.total_byte_size))
            corrupt = [pos-1]
            if code == 8:
                corrupt.append(col.data_page_offset-1)
            for offset in corrupt:
                bad = bytearray(data)
                bad[offset] ^= 1
                self.dst.write_bytes(bad)
                err = subprocess.run([PQR, "list-read", self.dst, self.out, "1"], capture_output=True, timeout=5)
                self.assertEqual(err.returncode, 1)
                self.assertIn(b"checksum mismatch", err.stderr)

    def test_list_compression(self):
        rows = [[i % 17, None]*100 for i in range(12)] + [[], None, [7, 5]]
        self.src.write_bytes(transport(rows))
        for codec in ("gzip", "brotli", "zstd", "lz4", "lzo", "legacy-lz4"):
            for cmd in ("list-write", "list-v2-write"):
                with self.subTest(codec=codec, cmd=cmd):
                    run(PQR, cmd, self.src, self.dst, "1", "10", "3", "dict", codec)
                    run(PQR, "list-read", self.dst, self.out, "1")
                    self.assertEqual(self.src.read_bytes(), self.out.read_bytes())
                    if codec not in ("lzo", "legacy-lz4"):
                        self.assertEqual(pq.read_table(self.dst, page_checksum_verification=True).column(0).to_pylist(), rows)

    def test_list_snappy_literal_tail(self):
        rng = random.Random(92)
        rows = [[None if j % 4 == 0 else rng.randrange(-2**63, 2**63) for j in range(256)] for _ in range(70)]
        self.src.write_bytes(transport(rows))
        run(PQR, "list-write", self.src, self.dst, "1", "70", "70", "plain", "snappy")
        data = self.dst.read_bytes()
        h, n = parse(spec.PageHeader, data[4:])
        body = pa.Codec("snappy").decompress(data[4+n:4+n+h.compressed_page_size],
                                              h.uncompressed_page_size, asbytes=True)
        start = 4+int.from_bytes(body[:4], "little")
        start += 4+int.from_bytes(body[start:start+4], "little")
        self.assertEqual(body[start:], self.src.read_bytes()[8+4*70*256:])
        self.assertLess(h.compressed_page_size, len(body))
        self.assertEqual(pq.read_table(self.dst).column(0).to_pylist(), rows)
        run(RS, "list-read", self.dst, self.out, "1")
        self.assertEqual(self.src.read_bytes(), self.out.read_bytes())

    def test_list_snappy_fragments(self):
        self.check_snappy_fragments(False)

    def test_list_snappy_v2_fragments(self):
        self.check_snappy_fragments(True)

    def check_snappy_fragments(self, v2):
        # Reframe a PLAIN page as literal-only Snappy, choosing the cuts
        # independently of the producer's normal block boundaries.
        rows = [None, [], [None, -2**63], list(range(3000)), [2**63-1]]
        expected = transport(rows)
        self.src.write_bytes(expected)
        cmd = "list-v2-nocrc-write" if v2 else "list-write"
        run(PQR, cmd, self.src, self.dst, "1", "5", "5", "plain", "none")
        data = self.dst.read_bytes()
        h, n = parse(spec.PageHeader, data[4:])
        raw = data[4+n:4+n+h.uncompressed_page_size]
        levels = len(raw) - 8*3002

        start = levels if v2 else 0
        if v2:
            p = h.data_page_header_v2
            self.assertEqual(start, p.repetition_levels_byte_length + p.definition_levels_byte_length)
            p.is_compressed = True

        def reframe(cuts, extra=b""):
            stored = bytearray(raw[:start])
            length = len(raw)-start
            while length >= 128:
                stored.append(128 | (length & 127))
                length >>= 7
            stored.append(length)
            prev = start
            for stop in [*cuts, len(raw)]:
                stored.extend(struct.pack("<BH", 244, stop-prev-1))
                stored.extend(raw[prev:stop])
                prev = stop
            stored.extend(extra)
            h.compressed_page_size = len(stored)
            if v2:
                h.crc = int.from_bytes(zlib.crc32(stored).to_bytes(4, "little"), "little", signed=True)
            header = pack(h)
            meta = footer(data)
            rg = meta.row_groups[0]
            col = rg.columns[0].meta_data
            col.codec = 1
            col.total_compressed_size = len(header)+len(stored)
            col.total_uncompressed_size = rg.total_byte_size = len(header)+len(raw)
            self.dst.write_bytes(replace_footer(data[:4]+header+stored+data[4+n+len(raw):], meta))

        for i in range(8):
            reframe([levels+4096+i, levels+12288+i, len(raw)-8+i])
            self.assertEqual(pq.read_table(self.dst, page_checksum_verification=True).column(0).to_pylist(), rows)
            run(PQR, "list-reuse-read", self.dst, self.out, "2")
            self.assertEqual(self.out.read_bytes(), expected)
        if v2:
            # Check the complete stored body before borrowing literals.
            original = self.dst.read_bytes()
            page, length = parse(spec.PageHeader, original[4:])
            for at in (0, p.repetition_levels_byte_length, page.compressed_page_size-1):
                corrupt = bytearray(original)
                corrupt[4+length+at] ^= 1
                self.dst.write_bytes(corrupt)
                bad = subprocess.run([PQR, "list-read", self.dst, self.out, "1"], capture_output=True, timeout=5)
                self.assertEqual(bad.returncode, 1)
                self.assertIn(b"checksum mismatch", bad.stderr)
        # Tiny nonfinal literals must fall back to ordinary decompression.
        for cuts in ([], [start+2], [levels-1+start], [levels+4097, levels+4098]):
            reframe(cuts)
            run(PQR, "list-read", self.dst, self.out, "1")
            self.assertEqual(self.out.read_bytes(), expected)
        # Mark the initial null list as present without adding value bytes.
        original = raw
        raw = bytearray(original)
        if v2:
            def_header = p.repetition_levels_byte_length
            p.num_nulls -= 1
        else:
            def_header = 4 + int.from_bytes(raw[:4], "little") + 4
        while raw[def_header] & 128:
            def_header += 1
        raw[def_header+1] |= 3
        reframe([levels+4097])
        bad = subprocess.run([PQR, "list-read", self.dst, self.out, "1"], capture_output=True, timeout=5)
        self.assertEqual(bad.returncode, 1)
        self.assertIn(b"bad fragmented INT64", bad.stderr)
        raw = original
        if v2:
            p.num_nulls += 1
        reframe([levels+4097], b"\0")
        bad = subprocess.run([PQR, "list-read", self.dst, self.out, "1"], capture_output=True, timeout=5)
        self.assertEqual(bad.returncode, 1)

    def test_list_v2_without_crc(self):
        rows = [[None, 0, 7], None, [], [None], [3, 4, 3]*90, [None, -5], [2**63-1, -2**63], [0]]
        self.src.write_bytes(transport(rows))
        for enc in ("plain", "dict", "delta", "split"):
            for codec in ("none", "snappy"):
                for writer in (PQR, RS):
                    with self.subTest(enc=enc, codec=codec, writer=writer):
                        args = 4, 4, enc, codec
                        run(writer, "list-reuse-v2-nocrc-write", self.src, self.dst, "2", *map(str, args))
                        layout(self.dst.read_bytes(), rows, *args, v2=True)
                        self.assertEqual(pq.read_table(self.dst).column(0).to_pylist(), rows)
                        for reader in (PQR, RS):
                            run(reader, "list-read", self.dst, self.out, "1")
                            self.assertEqual(self.src.read_bytes(), self.out.read_bytes())
        for cmd in ("list-write", "list-v2-write"):
            run(PQR, cmd, self.src, self.dst, "1", "4", "4", "plain", "none")
            with self.assertRaisesRegex(ValueError, "unexpected LIST page"):
                layout(self.dst.read_bytes(), rows, 4, 4, "plain", "none", v2=True)

    def test_list_v2_snappy_flags(self):
        # Same column, one compressible page and one page with only eight
        # bytes. A V2 writer may decide independently for each data page.
        rows = [[7]*8192, [None], [], [-42]]
        self.src.write_bytes(transport(rows))
        args = 4, 2, "plain", "snappy"
        run(PQR, "list-v2-nocrc-write", self.src, self.dst, "1", *map(str, args))
        data = self.dst.read_bytes()
        self.assertEqual(layout(data, rows, *args, v2=True), 1)
        h, n = parse(spec.PageHeader, data[4:])
        self.assertTrue(h.data_page_header_v2.is_compressed)
        # Remove field 7. Thrift's default must still decompress values,
        # and the following page explicitly disables compression.
        h.data_page_header_v2.is_compressed = None
        header = pack(h)
        self.assertEqual(len(header), n-1)
        meta = footer(data)
        rg = meta.row_groups[0]
        col = rg.columns[0].meta_data
        col.total_compressed_size -= 1
        col.total_uncompressed_size -= 1
        rg.total_byte_size -= 1
        altered = replace_footer(data[:4]+header+data[4+n:], meta)
        self.assertEqual(layout(altered, rows, *args, v2=True), 1)
        self.dst.write_bytes(altered)
        self.assertEqual(pq.read_table(self.dst).column(0).to_pylist(), rows)
        for reader in (PQR, RS):
            run(reader, "list-read", self.dst, self.out, "1")
            self.assertEqual(self.out.read_bytes(), self.src.read_bytes())
        h.data_page_header_v2.is_compressed = False
        self.dst.write_bytes(data[:4]+pack(h)+data[4+n:])
        with self.assertRaisesRegex(ValueError, "counts or compression"):
            layout(self.dst.read_bytes(), rows, *args, v2=True)
        self.out.unlink()
        bad = subprocess.run([PQR, "list-read", self.dst, self.out, "1"], capture_output=True, timeout=5)
        self.assertEqual(bad.returncode, 1)
        self.assertFalse(self.out.exists())

    def test_list_delta_widths(self):
        # One page per width. The first 256 differences span [0, 2**bits-1]
        # after subtracting the minimum, then end with a partial miniblock.
        rows = []
        for bits in range(65):
            row = [0]
            for i in range(273):
                step = (1 << bits)-1 if i % 32 else 0
                if bits == 64:
                    step -= 1 << 63
                row.append((row[-1] + step + 2**63) % 2**64 - 2**63)
            rows.append(row)
        self.src.write_bytes(transport(rows))
        for writer in (PQR, RS):
            run(writer, "list-v2-nocrc-write", self.src, self.dst, "1", "1", "1", "delta", "none")
            data = self.dst.read_bytes()
            layout(data, rows, 1, 1, "delta", "none", v2=True)
            for bits, rg in enumerate(footer(data).row_groups):
                pos = rg.columns[0].meta_data.data_page_offset
                h, n = parse(spec.PageHeader, data[pos:pos+256])
                p = h.data_page_header_v2
                start = pos + n + p.repetition_levels_byte_length + p.definition_levels_byte_length
                # Skip block size, miniblock count, value count, first value
                # and minimum delta. Inspect the actual four width bytes.
                for _ in range(5):
                    while data[start] & 128:
                        start += 1
                    start += 1
                self.assertEqual(data[start:start+4], bytes([bits])*4)
            self.assertEqual(pq.read_table(self.dst).column(0).to_pylist(), rows)
            for reader in (PQR, RS):
                run(reader, "list-read", self.dst, self.out, "1")
                self.assertEqual(self.src.read_bytes(), self.out.read_bytes())

    def test_list_hybrid_repetitions(self):
        # After one group of eight positions the first list has 29 more
        # elements. The next packed group starts at position 37.
        rows = [list(range(37)), None, [], [None], list(range(70)), [2]*72,
                [3]*73, list(range(137)), [None, 1]*4100]
        self.src.write_bytes(transport(rows))
        for cmd in ("list-write", "list-v2-write"):
            for page in (1, len(rows)):
                run(PQR, cmd, self.src, self.dst, "1", str(len(rows)), str(page), "plain", "none")
                data = self.dst.read_bytes()
                h, n = parse(spec.PageHeader, data[4:])
                pos = 4+n
                if h.type == 0:
                    size = int.from_bytes(data[pos:pos+4], "little")
                    pos += 4
                else:
                    size = h.data_page_header_v2.repetition_levels_byte_length
                self.assertEqual(data[pos:pos+4], bytes([3, 254, 58, 1]))
                if page == 1:
                    self.assertEqual(size, 4)
                else:
                    self.assertLess(size, 64)
                self.assertEqual(pq.read_table(self.dst, page_checksum_verification=True).column(0).to_pylist(), rows)
                for reader in (PQR, RS):
                    run(reader, "list-read", self.dst, self.out, "1")
                    self.assertEqual(self.src.read_bytes(), self.out.read_bytes())

    def test_list_hybrid_header_cost(self):
        # One 24-position run between two large packed ranges saves one
        # byte but needs a second two-byte packed run header.
        rows = [[3]*24]*22 + [[4]*32] + [[5]*24]*22
        self.src.write_bytes(transport(rows))
        run(PQR, "list-v2-write", self.src, self.dst, "1", "45", "45", "plain", "none")
        data = self.dst.read_bytes()
        h, n = parse(spec.PageHeader, data[4:])
        self.assertEqual(h.data_page_header_v2.repetition_levels_byte_length, 138)
        self.assertEqual(data[4+n:6+n], bytes([145, 2]))  # 136 packed groups
        self.assertEqual(pq.read_table(self.dst).column(0).to_pylist(), rows)

    def test_list_dictionary_offsets(self):
        rows = [row for base in (-10000, 0, 50000) for row in
                (None, [base, None], [base+i for i in range(900)], [], [base, base+1]*9)]
        expected = transport(rows)
        self.src.write_bytes(expected)
        for cmd in ("list-write", "list-v2-write"):
            for codec in ("none", "snappy"):
                run(PQR, cmd, self.src, self.dst, "1", "5", "2", "dict", codec)
                data = self.dst.read_bytes()
                for sentinel in (0, None):
                    meta = footer(data)
                    col = meta.row_groups[1].columns[0].meta_data
                    col.data_page_offset = col.dictionary_page_offset
                    col.dictionary_page_offset = sentinel
                    self.dst.write_bytes(replace_footer(data, meta))
                    run(PQR, "list-reuse-read", self.dst, self.out, "2")
                    self.assertEqual(self.out.read_bytes(), expected)
                self.out.unlink()
                for shift in (-1, 1):
                    meta = footer(data)
                    meta.row_groups[1].columns[0].meta_data.data_page_offset += shift
                    self.dst.write_bytes(replace_footer(data, meta))
                    bad = subprocess.run([PQR, "list-read", self.dst, self.out, "1"], capture_output=True, timeout=5)
                    self.assertEqual(bad.returncode, 1)
                    self.assertIn(b"dictionary size", bad.stderr)
                    self.assertFalse(self.out.exists())

    def test_list_encoding_counts(self):
        rows = [[1, 2], None, [3], [], [None], [4], [2, 1]]
        self.src.write_bytes(transport(rows))
        for v2 in (False, True):
            cmd = "list-v2-nocrc-write" if v2 else "list-write"
            run(PQR, cmd, self.src, self.dst, "1", "5", "2", "dict", "none")
            data = self.dst.read_bytes()
            args = rows, 5, 2, "dict", "none", v2
            layout(data, *args)
            meta = footer(data)
            col = meta.row_groups[0].columns[0].meta_data
            self.assertEqual([(e.page_type, e.encoding, e.count) for e in col.encoding_stats],
                             [(2, 0, 1), (3 if v2 else 0, 8, 3)])
            # The inventory order is immaterial. A missing, duplicated
            # or incorrectly counted entry is a writer regression.
            col.encoding_stats.reverse()
            layout(replace_footer(data, meta), *args)
            a, b = col.encoding_stats
            for entries in ([a], [a, b, b], None):
                col.encoding_stats = entries
                with self.assertRaisesRegex(ValueError, "encoding counts"):
                    layout(replace_footer(data, meta), *args)
            a.count -= 1
            col.encoding_stats = [a, b]
            with self.assertRaisesRegex(ValueError, "encoding counts"):
                layout(replace_footer(data, meta), *args)

    def test_list_page_level_oracle(self):
        self.assertEqual(level_stream(bytes([6, 1, 3, 0b11110100]), 1, 6), bytes([1, 1, 1, 0, 0, 1]))
        for bad in (b"", b"\x80"*5, b"\x00\x00", b"\x03", b"\x06\x00", b"\x04\x04", b"\x04\x00\x00"):
            with self.assertRaises(ValueError):
                level_stream(bad, 2, 2)
        rows = [[7, None], [8], None, []]
        self.src.write_bytes(transport(rows))
        for v2 in (False, True):
            cmd = "list-v2-nocrc-write" if v2 else "list-write"
            run(PQR, cmd, self.src, self.dst, "1", "4", "2", "plain", "snappy")
            for first in ([[7], [None, 8]], [[None, 7], [8]]):
                with self.assertRaisesRegex(ValueError, "page levels"):
                    layout(self.dst.read_bytes(), first+rows[2:], 4, 2, "plain", "snappy", v2)

    def test_list_hybrid_multi_page(self):
        # Vary packed alignment, RLE header width and the last partial page.
        rng = random.Random(104)
        lengths = (22, 23, 24, 25, 31, 32, 33, 36, 44, 63, 64, 65, 128, 129, 257, 1024)
        rows = [None, [], [None]]
        for _ in range(194):
            rows.append([None if rng.randrange(7) == 0 else rng.randrange(-2**63, 2**63)
                         for _ in range(rng.choice(lengths))])
        expected = transport(rows)
        self.src.write_bytes(expected)
        for v2 in (False, True):
            for enc in ("plain", "split", "delta", "dict"):
                for codec in ("none", "snappy"):
                    for writer in (PQR, RS):
                        with self.subTest(v2=v2, enc=enc, codec=codec, writer=writer):
                            args = 41, 9, enc, codec
                            cmd = "list-v2-nocrc-write" if v2 else "list-write"
                            run(writer, cmd, self.src, self.dst, "1", *map(str, args))
                            layout(self.dst.read_bytes(), rows, *args, v2=v2)
                            self.assertEqual(pq.read_table(self.dst).column(0).to_pylist(), rows)
                            for engine in (PQR, RS):
                                run(engine, "list-read", self.dst, self.out, "1")
                                self.assertEqual(self.out.read_bytes(), expected)
