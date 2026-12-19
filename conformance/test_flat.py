"""Low-level compact INT64 values and optional i16 definition levels."""
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import check_page_encodings, footer, parse, replace_footer, spec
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


def layout(data, rows, optional, group, page, encoding, codec, *, prefix=None):
    """Check the actual V1 wire layout before timing either implementation."""
    meta = footer(data)
    flags = [optional] if isinstance(optional, (bool, int)) else optional
    if (meta.num_rows, len(meta.schema), len(meta.row_groups)) != (rows, len(flags)+1, (rows+group-1)//group):
        raise ValueError("unexpected flat table dimensions")
    for i, field in enumerate(meta.schema[1:]):
        if (field.type, field.repetition_type, field.name) != (spec.Type.INT64, int(flags[i]), f"c{i}"):
            raise ValueError("unexpected flat schema")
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
            if (col.statistics is not None or chunk.offset_index_offset is not None or
                    chunk.column_index_offset is not None):
                raise ValueError("unexpected statistics or page indexes")
            start = pos
            raw = 0
            observed = []
            pages = (count+page-1)//page
            encoded, keys = prefix(g, i) if prefix else (pages if encoding == "dict" else 0, None)
            if not 0 <= encoded <= pages or (col.dictionary_page_offset is not None) != bool(encoded):
                raise ValueError("unexpected dictionary fallback")
            if encoded:
                h, n = parse(spec.PageHeader, data[pos:pos+256])
                if (h.type != 2 or h.crc is not None or h.dictionary_page_header.encoding != 0
                        or col.dictionary_page_offset != pos):
                    raise ValueError("unexpected dictionary header")
                if keys is not None and (h.dictionary_page_header.num_values != keys
                                         or h.uncompressed_page_size != 8*keys):
                    raise ValueError("unexpected dictionary size")
                observed.append((h.type, h.dictionary_page_header.encoding))
                pos += n + h.compressed_page_size
                raw += n + h.uncompressed_page_size
            if col.data_page_offset != pos:
                raise ValueError("wrong data offset")
            for first in range(0, count, page):
                h, n = parse(spec.PageHeader, data[pos:pos+256])
                if h.type != 0 or h.crc is not None:
                    raise ValueError("expected data page V1 without checksum")
                header = h.data_page_header
                observed.append((h.type, header.encoding))
                if (header.num_values, header.encoding) != (min(page, count-first), 8 if first < encoded*page else 0):
                    raise ValueError("unexpected page rows or encoding")
                pos += n + h.compressed_page_size
                raw += n + h.uncompressed_page_size
            check_page_encodings(col, observed)
            if (pos - start, raw) != (col.total_compressed_size, col.total_uncompressed_size):
                raise ValueError("unexpected chunk size")
            total += raw
        if total != rg.total_byte_size:
            raise ValueError("unexpected row group size")
    if pos != len(data)-8-int.from_bytes(data[-8:-4], "little"):
        raise ValueError("unexpected auxiliary data")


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
            for enc in ("plain", "dict"):
                for level, values, error in [
                    (2, [], b"invalid INT64 definition"), (-1, [], b"invalid INT64 definition"),
                    (1, [], b"missing INT64 values"), (0, [5], b"surplus INT64 values"),
                ]:
                    src.write_bytes(struct.pack("<BQhhq", 1, 2, 1, level, 7)
                                    + b"".join(struct.pack("<q", v) for v in values))
                    p = subprocess.run([PQR, "flat-write", src, dst, "1", "2", "1", enc, "none"],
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
