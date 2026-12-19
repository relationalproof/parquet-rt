"""Byte-exact exchange of optional binary values with arrow-rs typed columns."""
from pathlib import Path
import random
import tempfile
import unittest
import zlib

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import exact, footer, parse, spec
from conformance.test_matrix import PQR, RS, run
from conformance.test_page_index import region
from perf import binary, floats


class BinaryBench(unittest.TestCase):
    def test_binary_v2_interop(self):
        self.interop(binary.CASES)

    def test_mixed_binary_interop(self):
        self.interop(binary.MIXED)

    def interop(self, cases):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst, back = (Path(tmp)/name for name in ("seed", "file", "back"))
            rows, page = 16507, 8192
            for case in cases:
                kind, shape, enc, codec = case
                raw = binary.seed(src, kind, shape, rows)
                for writer in (PQR, RS):
                    with self.subTest(case=case, writer=writer):
                        run(writer, "binary-reuse-write", src, dst, "2", kind, enc, codec, str(page))
                        floats.layout(dst, case, rows, raw, page)
                        for reader in (PQR, RS):
                            run(reader, "binary-reuse-read", dst, back, "2", kind)
                            self.assertEqual(back.read_bytes(), raw)

    def test_binary_layout_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = (Path(tmp)/name for name in ("seed", "file"))
            for kind, enc in (("BYTE_ARRAY", "length"), ("FIXED_LEN_BYTE_ARRAY", "split")):
                case = (kind, "periodic", enc, "snappy")
                raw = binary.seed(src, kind, "periodic", 8192)
                for writer in (PQR, RS):
                    run(writer, "binary-write", src, dst, "1", kind, enc, "snappy", "4096")
                    self.assertEqual(floats.layout(dst, case, 8192, raw, 4096), 2)
                    with self.assertRaisesRegex(ValueError, "header|size"):
                        floats.layout(dst, case, 8192, raw, 8192)
                    with self.assertRaisesRegex(ValueError, "payload|value bytes"):
                        floats.layout(dst, case, 8192, raw[:-1]+bytes([raw[-1]^1]), 4096)
                    with self.assertRaisesRegex(ValueError, "header"):
                        floats.layout(dst, (kind, "periodic", "plain", "snappy"), 8192, raw, 4096)

    def test_binary_length_oracle(self):
        # Four 32-value miniblocks with a negative minimum delta.
        stream = bytes([128, 1, 4, 3, 6, 5, 3, 0, 0, 0, 40]) + bytes(11)
        binary.check_lengths(stream, [3, 0, 2])
        for data in (stream[:-1], stream+b"x", stream[:6]+bytes([33])+stream[7:],
                     stream[:4]+bytes([4])+stream[5:], bytes([128])*5):
            with self.assertRaises(ValueError):
                binary.check_lengths(data, [3, 0, 2])

    def test_binary_snappy_rewrite(self):
        # The physical benchmark disables CRC and indexes. Exercise the same
        # large pages with both enabled and a partial final page.
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = (Path(tmp)/name for name in ("seed", "file"))
            for kind, shape, enc in (("BYTE_ARRAY", "random", "plain"),
                                     ("FIXED_LEN_BYTE_ARRAY", "periodic", "split"),
                                     ("BYTE_ARRAY", "skewed", "plain"),
                                     ("BYTE_ARRAY", "prefix", "plain"),
                                     ("BYTE_ARRAY", "prefix", "length"),
                                     ("FIXED_LEN_BYTE_ARRAY", "prefix", "plain"),
                                     ("FIXED_LEN_BYTE_ARRAY", "skewed", "plain")):
                with self.subTest(kind=kind, shape=shape, enc=enc):
                    binary.seed(src, kind, shape, 16601)
                    run(PQR, "physical-indexed", src, dst, enc, "snappy", "8192")
                    data = dst.read_bytes()
                    chunk, = footer(data).row_groups[0].columns
                    pages = exact(spec.OffsetIndex, region(data, chunk, "offset_index")).page_locations
                    self.assertEqual([p.first_row_index for p in pages], [0, 8192, 16384])
                    total = 0
                    for location in pages:
                        page = data[location.offset:location.offset+location.compressed_page_size]
                        h, n = parse(spec.PageHeader, page)
                        self.assertEqual(h.compressed_page_size, len(page)-n)
                        self.assertEqual(h.crc & 0xffffffff, zlib.crc32(page[n:]))
                        if h.data_page_header_v2.num_rows == 8192:
                            self.assertTrue(h.data_page_header_v2.is_compressed)
                            self.assertLess(h.compressed_page_size, h.uncompressed_page_size)
                        total += h.uncompressed_page_size + n
                    self.assertEqual(chunk.meta_data.total_uncompressed_size, total)
                    self.assertTrue(pq.read_table(dst, page_checksum_verification=True).equals(pq.read_table(src)))

    def test_binary_snappy_sampling(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = (Path(tmp)/name for name in ("seed", "file"))
            for rows in (4095, 4096, 4097):
                for enc in ("plain", "split"):
                    for region_id in (0, 1, 2):
                        with self.subTest(rows=rows, enc=enc, region=region_id):
                            raw = bytearray(random.Random(132).randbytes(16*rows))
                            if enc == "plain":
                                start = (len(raw)-8192)*region_id//2
                                raw[start:start+8192] = bytes(8192)
                            else:
                                # Only two of sixteen lanes compress well.
                                for lane in (7*region_id, 7*region_id+1):
                                    raw[lane::16] = bytes(rows)
                            values = pa.Array.from_buffers(pa.binary(16), rows, [None, pa.py_buffer(raw)])
                            table = pa.table({"x": values})
                            pq.write_table(table, src, use_dictionary=False)
                            run(PQR, "physical-v2", src, dst, enc, "snappy")
                            data = dst.read_bytes()
                            c = footer(data).row_groups[0].columns[0].meta_data
                            h, _ = parse(spec.PageHeader, data[c.data_page_offset:])
                            self.assertTrue(h.data_page_header_v2.is_compressed)
                            self.assertLess(h.compressed_page_size, h.uncompressed_page_size)
                            self.assertTrue(pq.read_table(dst, page_checksum_verification=True).equals(table))

    def test_binary_prefix_transitions(self):
        # Change the common prefix, null density and suffix sizes at page
        # boundaries. One page also crosses the maximum COPY_2 distance.
        rng = random.Random(491)
        rows = []
        for length in (3, 4, 8, 11, 12, 63, 64, 65):
            prefix = rng.randbytes(length)
            for i in range(512):
                if i == 250 and length == 8:
                    rows.append(rng.randbytes(66000))
                elif i > 8 and i % 17 == 0:
                    rows.append(None)
                elif i > 8 and i % 11 == 0:
                    rows.append(b"")
                else:
                    rows.append(prefix + rng.randbytes(rng.randrange(1, 80)))
        rows.extend([None]*512 + [b"", None, b"tail"])
        table = pa.table({"x": pa.array(rows, pa.binary())})
        with tempfile.TemporaryDirectory() as tmp:
            src, dst, back = (Path(tmp)/name for name in ("seed", "file", "back"))
            pq.write_table(table, src, compression="snappy", data_page_size=1024)
            for enc in ("plain", "length", "dict"):
                with self.subTest(enc=enc):
                    run(PQR, "physical-indexed", src, dst, enc, "snappy", "512")
                    run(PQR, "physical", dst, back)
                    for path in (dst, back):
                        self.assertTrue(pq.read_table(path, page_checksum_verification=True).equals(table))
