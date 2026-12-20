"""Low-level compact INT64 values and optional i16 definition levels."""
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest
import zlib

import pyarrow as pa
import pyarrow.parquet as pq

from conformance import flat_index
from conformance.idl import check_page_encodings, footer, level_stream, parse, replace_footer, spec
from conformance.test_matrix import PQR, RS, run


def transport(values, optional):
    levels = b"".join(b"\x00\x00" if v is None else b"\x01\x00" for v in values) if optional else b""
    return (struct.pack("<BQ", optional, len(values)) + levels +
            b"".join(struct.pack("<q", v) for v in values if v is not None))


def batch_transport(columns, optional):
    chunks = []
    for values, flag in zip(columns, optional, strict=True):
        data = transport(values, flag)
        chunks.append(struct.pack("<Q", len(data)) + data)
    return b"".join(chunks)


def check_crc(header, body, crc):
    if (header.crc is not None) != crc or (crc and header.crc & 0xffffffff != zlib.crc32(body)):
        raise ValueError("wrong flat page CRC")


def check_v2(h, body, batch, optional, codec):
    p = h.data_page_header_v2
    nulls = batch.count(None)
    levels = p.definition_levels_byte_length
    if (p.num_rows != len(batch) or p.num_nulls != nulls or p.repetition_levels_byte_length != 0
            or levels < 0 or levels > min(len(body), h.uncompressed_page_size)
            or bool(levels) != optional or p.statistics is not None):
        raise ValueError("wrong flat V2 counts or levels")
    if optional and level_stream(body[:levels], 1, len(batch)) != bytes(v is not None for v in batch):
        raise ValueError("wrong flat V2 definitions")
    raw_size = h.uncompressed_page_size - levels
    values = body[levels:]
    compressed = p.is_compressed is not False
    if compressed:
        if codec != "snappy":
            raise ValueError("unexpected flat V2 compression")
        values = pa.Codec(codec).decompress(values, raw_size, asbytes=True)
    present = len(batch)-nulls
    if len(values) != raw_size or (p.encoding in (0, 9) and raw_size != 8*present):
        raise ValueError("wrong flat V2 value length")
    if p.encoding == 5 and present and values[:3] != b"\x80\x02\x04":
        raise ValueError("unexpected INT64 delta block size")
    return int(compressed)


def layout(data, rows, optional, group, page, encoding, codec, *, prefix=None, v2_columns=None,
           crc=False, indexed=False, full_histograms=False, bloom_bytes=0):
    """Check page headers, sizes and optional V2 levels before timing either implementation."""
    meta = footer(data)
    v2 = v2_columns is not None
    compressed = 0
    code = {"dict": 8, "plain": 0, "delta": 5, "split": 9}[encoding]
    flags = [optional] if isinstance(optional, (bool, int)) else optional
    if (meta.num_rows, len(meta.schema), len(meta.row_groups)) != (rows, len(flags)+1, (rows+group-1)//group):
        raise ValueError("unexpected flat table dimensions")
    for i, field in enumerate(meta.schema[1:]):
        if (field.type, field.repetition_type, field.name) != (spec.Type.INT64, int(flags[i]), f"c{i}"):
            raise ValueError("unexpected flat schema")
    if indexed and (not v2 or len(meta.column_orders or []) != len(flags)
                    or any(order.TYPE_ORDER is None for order in meta.column_orders)):
        raise ValueError("expected flat V2 TYPE_ORDER columns")
    regions = []
    pos = 4
    for g, rg in enumerate(meta.row_groups):
        if len(rg.columns) != len(flags):
            raise ValueError("wrong chunk count")
        total = 0
        for i, chunk in enumerate(rg.columns):
            if chunk.meta_data.path_in_schema != [f"c{i}"]:
                raise ValueError("wrong column path")
            col = chunk.meta_data
            count = min(group, rows - g * group)
            if (rg.num_rows, col.num_values, col.codec) != (count, count, int(codec == "snappy")):
                raise ValueError("unexpected group size or codec")
            if ((col.statistics is not None) != indexed or (chunk.offset_index_offset is not None) != indexed
                    or (chunk.column_index_offset is not None) != indexed):
                raise ValueError("unexpected statistics or page indexes")
            start = pos
            raw = 0
            observed, locations = [], []
            pages = (count+page-1)//page
            encoded, keys = prefix(g, i) if prefix else (pages if encoding == "dict" else 0, None)
            if not 0 <= encoded <= pages or (col.dictionary_page_offset is not None) != bool(encoded):
                raise ValueError("unexpected dictionary fallback")
            if encoded:
                h, n = parse(spec.PageHeader, data[pos:pos+256])
                if (h.type != 2 or h.dictionary_page_header.encoding != 0
                        or col.dictionary_page_offset != pos):
                    raise ValueError("unexpected dictionary header")
                if keys is not None and (h.dictionary_page_header.num_values != keys
                                         or h.uncompressed_page_size != 8*keys):
                    raise ValueError("unexpected dictionary size")
                check_crc(h, data[pos+n:pos+n+h.compressed_page_size], crc)
                observed.append((h.type, h.dictionary_page_header.encoding))
                pos += n + h.compressed_page_size
                raw += n + h.uncompressed_page_size
            if col.data_page_offset != pos:
                raise ValueError("wrong data offset")
            for first in range(0, count, page):
                h, n = parse(spec.PageHeader, data[pos:pos+256])
                header = h.data_page_header_v2 if v2 else h.data_page_header
                locations.append((pos, n+h.compressed_page_size, first))
                take = min(page, count-first)
                expected = 0 if encoding == "dict" and first >= encoded*page else code
                if header is None or (h.type, header.num_values, header.encoding) != (3 if v2 else 0, take, expected):
                    raise ValueError("unexpected page rows or encoding")
                body = data[pos+n:pos+n+h.compressed_page_size]
                check_crc(h, body, crc)
                if v2:
                    at = g*group + first
                    compressed += check_v2(h, body, v2_columns[i][at:at+take], flags[i], codec)
                observed.append((h.type, header.encoding))
                pos += n + h.compressed_page_size
                raw += n + h.uncompressed_page_size
            check_page_encodings(col, observed)
            if indexed:
                flat_index.check(data, chunk, v2_columns[i][g*group:g*group+count], flags[i], page,
                                 locations, full_histograms=full_histograms)
                regions.extend([(chunk.column_index_offset, chunk.column_index_length),
                                (chunk.offset_index_offset, chunk.offset_index_length)])
                if bloom_bytes:
                    start_filter = col.bloom_filter_offset
                    header, used = parse(spec.BloomFilterHeader, data[start_filter:start_filter+128])
                    if header.numBytes != bloom_bytes or used+bloom_bytes != col.bloom_filter_length:
                        raise ValueError("wrong flat Bloom filter size")
                    regions.append((start_filter, col.bloom_filter_length))
            if (pos - start, raw) != (col.total_compressed_size, col.total_uncompressed_size):
                raise ValueError("unexpected chunk size")
            total += raw
        if total != rg.total_byte_size:
            raise ValueError("unexpected row group size")
    for start, size in sorted(regions):
        if pos != start or size <= 0:
            raise ValueError("wrong flat index extent")
        pos += size
    if pos != len(data)-8-int.from_bytes(data[-8:-4], "little"):
        raise ValueError("unexpected auxiliary data")
    return compressed


class Flat(unittest.TestCase):
    def test_flat_interop(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst, back = [Path(d) / name for name in ("input", "parquet", "back")]
            for optional in (True, False):
                values = [None if optional and i % 4 == 0 else (i*157) % 101 - 51 for i in range(1037)]
                values[1:3] = [-2**63, 2**63-1]
                src.write_bytes(transport(values, optional))
                for enc in ("plain", "dict"):
                    for codec in ("none", "snappy"):
                        for writer in (PQR, RS):
                            with self.subTest(optional=optional, encoding=enc, codec=codec, writer=writer):
                                run(writer, "flat-reuse-write", src, dst, "2", "513", "127", enc, codec)
                                layout(dst.read_bytes(), len(values), optional, 513, 127, enc, codec)
                                self.assertEqual(pq.ParquetFile(dst).read().column(0).to_pylist(), values)
                                for reader in (PQR, RS):
                                    run(reader, "flat-reuse-read", dst, back, "2")
                                    self.assertEqual(back.read_bytes(), src.read_bytes())

    def test_flat_edges(self):
        rng = random.Random(99)
        with tempfile.TemporaryDirectory() as d:
            src, dst, back = [Path(d) / name for name in ("input", "parquet", "back")]
            for values in ([], [None]*101, [42]*16 + [None]*33, list(range(65537)),
                           list(range(800)), [rng.randrange(-2**63, 2**63) for _ in range(513)]):
                src.write_bytes(transport(values, True))
                run(PQR, "flat-write", src, dst, "1", "100000", "16", "dict", "snappy")
                self.assertEqual(pq.ParquetFile(dst).read().column(0).to_pylist(), values)
                for reader in (PQR, RS):
                    run(reader, "flat-read", dst, back, "1")
                    self.assertEqual(back.read_bytes(), src.read_bytes())
                if values:
                    col = footer(dst.read_bytes()).row_groups[0].columns[0].meta_data
                    self.assertEqual(col.dictionary_page_offset is None,
                                     all(v is None for v in values))
            pq.write_table(pa.table({"n": [1, None, -3]*50}), dst, data_page_version="2.0",
                           compression="snappy", write_page_checksum=True)
            run(PQR, "flat-read", dst, back, "1")
            self.assertEqual(back.read_bytes(), transport([1, None, -3]*50, True))
            for typ in (pa.int32(), pa.uint64(), pa.timestamp("us")):
                pq.write_table(pa.table({"v": pa.array([1, 2], typ)}), dst)
                self.assertEqual(subprocess.run([PQR, "flat-read", dst, back, "1"], capture_output=True).returncode, 1)

    def test_flat_dictionary_prefix(self):
        # One column hits 65,536 keys on a page boundary. Another must roll
        # back the first key on its last page and has a null-only page.
        page = 32768
        group = page*4
        required = list(range(group)) + [8, 8, 9]
        optional = (list(range(page)) + [None]*page + list(range(page, 65535)) + [None]
                    + [65535, 65536] + [None]*(page-2) + [None, 9, 9])
        columns = [required, optional, [None]*len(required)]
        flags = [False, True, True]
        expected = [[(2, 65536), (3, 65535), (0, 0)], [(1, 2), (1, 1), (0, 0)]]
        with tempfile.TemporaryDirectory() as d:
            src, dst, back = [Path(d) / name for name in ("input", "parquet", "back")]
            src.write_bytes(batch_transport(columns, flags))
            for codec in ("none", "snappy"):
                run(PQR, "flat-reuse-batch-write", src, dst, "2", str(group), str(page), "dict", codec)
                data = dst.read_bytes()
                layout(data, len(required), flags, group, page, "dict", codec,
                       prefix=lambda g, i: expected[g][i])
                for rg in footer(data).row_groups:
                    for col, encs in zip(rg.columns, ({0, 3, 8}, {0, 3, 8}, {0, 3})):
                        self.assertEqual(set(col.meta_data.encodings), encs)
                self.assertEqual(pq.read_table(dst).to_pydict(), {f"c{i}": c for i, c in enumerate(columns)})
                for reader in (PQR, RS):
                    run(reader, "flat-reuse-batch-read", dst, back, "2")
                    self.assertEqual(back.read_bytes(), src.read_bytes())

    def test_flat_page_local_ids_and_levels(self):
        # One dictionary, different maximum ID on each page. Decode the
        # Snappy body independently before looking at the level and ID bytes.
        values = list(range(64))*8 + list(range(512)) + [None]*512 + [0, 1]*256
        with tempfile.TemporaryDirectory() as d:
            src, dst, back = [Path(d)/n for n in ("input", "file", "back")]
            src.write_bytes(transport(values, True))
            for codec in ("none", "snappy"):
                run(PQR, "flat-write", src, dst, "1", "2048", "512", "dict", codec)
                data = dst.read_bytes()
                layout(data, 2048, True, 2048, 512, "dict", codec)
                pos = footer(data).row_groups[0].columns[0].meta_data.data_page_offset
                for level, bits in [(1, 6), (1, 9), (0, 1), (1, 1)]:
                    h, n = parse(spec.PageHeader, data[pos:pos+256])
                    body = data[pos+n:pos+n+h.compressed_page_size]
                    if codec == "snappy":
                        body = pa.Codec(codec).decompress(body, h.uncompressed_page_size, asbytes=True)
                    # Three bytes of levels, one 512-position RLE run.
                    self.assertEqual(body[:8], bytes([3, 0, 0, 0, 128, 8, level, bits]))
                    pos += n + h.compressed_page_size
                self.assertEqual(pq.read_table(dst).column(0).to_pylist(), values)
                for reader in (PQR, RS):
                    run(reader, "flat-read", dst, back, "1")
                    self.assertEqual(back.read_bytes(), src.read_bytes())

    def test_flat_dictionary_offsets(self):
        # Mix declared and legacy offsets in the same file. A dictionary
        # buffer reused for group three must not retain values from group one.
        values = [None if i % 17 == 0 else (i//512)*10000 + i%247 for i in range(1536)]
        with tempfile.TemporaryDirectory() as d:
            src, dst, back = [Path(d)/n for n in ("input", "file", "back")]
            src.write_bytes(transport(values, True))
            for codec in ("none", "snappy"):
                run(PQR, "flat-write", src, dst, "1", "512", "64", "dict", codec)
                data = dst.read_bytes()
                for sentinel in (None, 0):
                    meta = footer(data)
                    col = meta.row_groups[1].columns[0].meta_data
                    col.data_page_offset = col.dictionary_page_offset
                    col.dictionary_page_offset = sentinel
                    dst.write_bytes(replace_footer(data, meta))
                    run(PQR, "flat-reuse-read", dst, back, "2")
                    self.assertEqual(back.read_bytes(), src.read_bytes())
                back.unlink()
                for shift in (-1, 1):
                    meta = footer(data)
                    meta.row_groups[1].columns[0].meta_data.data_page_offset += shift
                    dst.write_bytes(replace_footer(data, meta))
                    bad = subprocess.run([PQR, "flat-read", dst, back, "1"], capture_output=True, timeout=5)
                    self.assertEqual(bad.returncode, 1)
                    self.assertIn(b"dictionary size", bad.stderr)
                    self.assertFalse(back.exists())

    def test_flat_snappy_pages(self):
        rng = random.Random(33)
        with tempfile.TemporaryDirectory() as d:
            src, dst, back = [Path(d) / name for name in ("input", "parquet", "back")]
            # A random page, repeated integers, and an incomplete page in one group.
            values = [rng.randrange(-2**63, 2**63) for _ in range(8192)] + [13]*8200
            src.write_bytes(transport(values, False))
            for codec in ("none", "snappy"):
                run(PQR, "flat-write", src, dst, "1", "20000", "8192", "plain", codec)
                data = dst.read_bytes()
                layout(data, len(values), False, 20000, 8192, "plain", codec)
                if codec == "snappy":
                    h, n = parse(spec.PageHeader, data[4:260])
                    self.assertGreater(h.compressed_page_size, h.uncompressed_page_size)
                    offset = 4 + n + h.compressed_page_size
                    h, _ = parse(spec.PageHeader, data[offset:offset+256])
                    self.assertLess(h.compressed_page_size, h.uncompressed_page_size // 10)
                for reader in (PQR, RS):
                    run(reader, "flat-read", dst, back, "1")
                    self.assertEqual(back.read_bytes(), src.read_bytes())

    def test_flat_invalid_batches(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "input", Path(d) / "output"
            for cmd, encodings in (("flat-write", ("plain", "dict")),
                                   ("flat-v2-write", ("plain", "dict", "delta", "split"))):
                for enc in encodings:
                    for level, values, error in [
                        (2, [], b"invalid INT64 definition"), (-1, [], b"invalid INT64 definition"),
                        (1, [], b"missing INT64 values"), (0, [5], b"surplus INT64 values"),
                    ]:
                        src.write_bytes(struct.pack("<BQhhq", 1, 2, 1, level, 7)
                                        + b"".join(struct.pack("<q", v) for v in values))
                        p = subprocess.run([PQR, cmd, src, dst, "1", "2", "1", enc, "none"],
                                           capture_output=True, timeout=5)
                        self.assertEqual(p.returncode, 1)
                        self.assertIn(error, p.stderr)
                        self.assertFalse(dst.exists())

    def test_flat_encoded_reads(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "input", Path(d) / "output"
            values = [None if i % 9 == 0 else i - 30 for i in range(1033)]
            for encoding in ("DELTA_BINARY_PACKED", "BYTE_STREAM_SPLIT"):
                for version in ("1.0", "2.0"):
                    pq.write_table(pa.table({"v": values}), src, row_group_size=500,
                                   compression="snappy", write_page_checksum=True,
                                   data_page_version=version, use_dictionary=False,
                                   column_encoding=encoding)
                    run(PQR, "flat-read", src, dst, "1")
                    self.assertEqual(dst.read_bytes(), transport(values, True))
                    data = bytearray(src.read_bytes())
                    _, n = parse(spec.PageHeader, data[4:260])
                    data[4+n] ^= 1
                    src.write_bytes(data)
                    p = subprocess.run([PQR, "flat-read", src, dst, "1"], capture_output=True)
                    self.assertEqual(p.returncode, 1)
                    self.assertIn(b"checksum mismatch", p.stderr)

    def test_batch_interop(self):
        with tempfile.TemporaryDirectory() as d:
            raw, file, back = [Path(d) / name for name in ("input", "out", "back")]
            optional = [True, False, True, True]
            for rows in (0, 1031):
                columns = [[None if flag and (i+j) % (j+2) == 0 else i%41-j
                            for i in range(rows)] for j, flag in enumerate(optional)]
                raw.write_bytes(batch_transport(columns, optional))
                for enc, codec in (("plain", "none"), ("dict", "none"), ("plain", "snappy"), ("dict", "snappy")):
                    for writer in (PQR, RS):
                        run(writer, "flat-reuse-batch-write", raw, file, "2", "511", "73", enc, codec)
                        layout(file.read_bytes(), rows, optional, 511, 73, enc, codec)
                        self.assertEqual(pq.ParquetFile(file).read().to_pydict(),
                                         {f"c{i}": col for i, col in enumerate(columns)})
                        for reader in (PQR, RS):
                            run(reader, "flat-reuse-batch-read", file, back, "2")
                            self.assertEqual(raw.read_bytes(), back.read_bytes())

    def test_flat_v2_interop(self):
        flags = [False, True, True]
        columns = [
            [i % 43 - 19 for i in range(527)],
            [None if i % 3 == 0 else (i % 65) for i in range(527)],
            [None if i < 63 else -(i % 7) for i in range(527)],
        ]
        columns[0][0:2] = [-2**63, 2**63-1]
        with tempfile.TemporaryDirectory() as d:
            raw, file, back = [Path(d)/name for name in ("input", "file", "back")]
            raw.write_bytes(batch_transport(columns, flags))
            for enc in ("plain", "dict", "split", "delta"):
                for codec in ("none", "snappy"):
                    for writer, crc in [(PQR, True), (PQR, False), (RS, False)]:
                        with self.subTest(encoding=enc, codec=codec, writer=writer, crc=crc):
                            cmd = "flat-reuse-batch-v2-" + ("write" if crc else "nocrc-write")
                            run(writer, cmd, raw, file, "2", "257", "63", enc, codec)
                            layout(file.read_bytes(), 527, flags, 257, 63, enc, codec, v2_columns=columns, crc=crc)
                            table = pq.read_table(file, page_checksum_verification=True)
                            self.assertEqual(table.to_pydict(), {f"c{i}": c for i, c in enumerate(columns)})
                            for reader in (PQR, RS):
                                run(reader, "flat-reuse-batch-read", file, back, "2")
                                self.assertEqual(back.read_bytes(), raw.read_bytes())

    def test_flat_v2_definitions(self):
        with tempfile.TemporaryDirectory() as d:
            raw, file = Path(d)/"input", Path(d)/"file"
            raw.write_bytes(transport([None, 2, 3, None], True))
            run(PQR, "flat-v2-nocrc-write", raw, file, "1", "4", "4", "plain", "none")
            data = file.read_bytes()
            for error, values, crc in [
                ("definitions", [2, None, None, 3], False),
                ("counts", [None, None, None, 3], False),
                ("CRC", [None, 2, 3, None], True),
            ]:
                with self.assertRaisesRegex(ValueError, error):
                    layout(data, 4, True, 4, 4, "plain", "none", v2_columns=[values], crc=crc)

    def test_flat_v2_dictionary_fallback(self):
        page = 8192
        values = list(range(65537)) + [None]*page + [1, 2, 3]
        with tempfile.TemporaryDirectory() as d:
            raw, file, back = [Path(d)/name for name in ("input", "file", "back")]
            raw.write_bytes(transport(values, True))
            for writer in (PQR, RS):
                for codec in ("none", "snappy"):
                    run(writer, "flat-v2-nocrc-write", raw, file, "1", "100000", str(page), "dict", codec)
                    layout(file.read_bytes(), len(values), True, 100000, page, "dict", codec,
                           prefix=lambda g, i: (8, 65536), v2_columns=[values])
                    self.assertEqual(pq.read_table(file).column(0).to_pylist(), values)
                    for reader in (PQR, RS):
                        run(reader, "flat-read", file, back, "1")
                        self.assertEqual(raw.read_bytes(), back.read_bytes())

    def test_flat_v2_checksum(self):
        values = [None, 1, 2, 1, None, 4]*1000
        with tempfile.TemporaryDirectory() as d:
            raw, file, back = [Path(d)/name for name in ("input", "file", "back")]
            raw.write_bytes(transport(values, True))
            run(PQR, "flat-v2-write", raw, file, "1", "6000", "6000", "dict", "snappy")
            data = file.read_bytes()
            self.assertEqual(layout(data, 6000, True, 6000, 6000, "dict", "snappy",
                                    v2_columns=[values], crc=True), 1)
            col = footer(data).row_groups[0].columns[0].meta_data
            pos = col.data_page_offset
            h, n = parse(spec.PageHeader, data[pos:pos+256])
            for at in (pos-1, pos+n, pos+n+h.compressed_page_size-1):
                corrupt = bytearray(data)
                corrupt[at] ^= 1
                with self.assertRaisesRegex(ValueError, "CRC"):
                    layout(corrupt, 6000, True, 6000, 6000, "dict", "snappy", v2_columns=[values], crc=True)
                file.write_bytes(corrupt)
                bad = subprocess.run([PQR, "flat-read", file, back, "1"], capture_output=True)
                self.assertEqual(bad.returncode, 1)
                self.assertIn(b"checksum mismatch", bad.stderr)
                self.assertFalse(back.exists())

    def test_flat_v2_codecs(self):
        values = [None, 9, 9, 3, 0, 1, 4, 9]*200 + [None]
        with tempfile.TemporaryDirectory() as d:
            raw, file, back = [Path(d)/name for name in ("input", "file", "back")]
            for codec in ("lz4", "gzip", "brotli", "zstd", "lzo", "legacy-lz4"):
                for enc in ("dict", "delta", "split", "plain"):
                    with self.subTest(codec=codec, encoding=enc):
                        raw.write_bytes(transport(values, True))
                        run(PQR, "flat-reuse-v2-write", raw, file, "2", "1100", "500", enc, codec)
                        run(PQR, "flat-read", file, back, "1")
                        self.assertEqual(raw.read_bytes(), back.read_bytes())
                        if codec not in ("lzo", "legacy-lz4"):
                            table = pq.read_table(file, page_checksum_verification=True)
                            self.assertEqual(table.column(0).to_pylist(), values)

    def test_flat_v2_snappy_flags(self):
        page = 8192
        rng = random.Random(187)
        random_page = [rng.randrange(-2**63, 2**63) for _ in range(page)]
        repeated = [i % 37 for i in range(page)]
        with tempfile.TemporaryDirectory() as d:
            raw, file, back = [Path(d)/name for name in ("input", "file", "back")]
            for optional in (False, True):
                values = random_page + repeated + random_page
                if optional:
                    values = [None if i % 8 == 0 else v for i, v in enumerate(values)]
                raw.write_bytes(transport(values, optional))
                for enc in ("plain", "split", "delta"):
                    with self.subTest(encoding=enc, optional=optional):
                        run(PQR, "flat-v2-write", raw, file, "1", str(len(values)), str(page), enc, "snappy")
                        data = file.read_bytes()
                        self.assertEqual(layout(data, len(values), optional, len(values), page, enc, "snappy",
                                                v2_columns=[values], crc=True), 1)
                        pos = footer(data).row_groups[0].columns[0].meta_data.data_page_offset
                        for compressed in (False, True, False):
                            h, n = parse(spec.PageHeader, data[pos:pos+256])
                            self.assertIs(h.data_page_header_v2.is_compressed, compressed)
                            pos += n + h.compressed_page_size
                        table = pq.read_table(file, page_checksum_verification=True)
                        self.assertEqual(table.column(0).to_pylist(), values)
                        for reader in (PQR, RS):
                            run(reader, "flat-read", file, back, "1")
                            self.assertEqual(raw.read_bytes(), back.read_bytes())
