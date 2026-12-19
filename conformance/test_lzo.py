"""Use liblzo2 as a separate codec oracle. Parquet stores raw LZO1X blocks."""
import ctypes as c
from pathlib import Path
import random
import tempfile
import unittest

from conformance.test_pages import decode
from conformance.test_wire import single_page


def lzo(data, size=None):
    lib = c.CDLL("liblzo2.so.2")
    op = lib.lzo1x_1_compress if size is None else lib.lzo1x_decompress_safe
    op.argtypes = [c.c_void_p, c.c_size_t, c.c_void_p, c.POINTER(c.c_size_t), c.c_void_p]
    length = c.c_size_t(len(data) + len(data) // 16 + 67 if size is None else size)
    out = c.create_string_buffer(length.value)
    rc = op(data, len(data), out, c.byref(length), c.create_string_buffer(1 << 20))
    if rc != 0:
        raise ValueError(f"liblzo2 returned {rc}")
    return out.raw[:length.value]


class Lzo(unittest.TestCase):
    def test_lzo_read(self):
        rng = random.Random(751)
        noise = rng.randbytes(31000)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "one"
            for data in (bytes(8), bytes(4096), noise * 3, rng.randbytes(65536), b"abcd" * 40000):
                with self.subTest(size=len(data)):
                    path.write_bytes(single_page(data, lzo(data), 3))
                    self.assertEqual(decode(path), data)

    def test_lzo_write(self):
        import subprocess
        import zlib
        import pyarrow.parquet as pq
        from conformance.test_pages import PQR

        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "src", Path(d) / "dst"
            noise = random.Random(332).randbytes(8192)
            for raw in (bytes(8192), (b"foo1234Xfoo1234Y" * 256), noise + noise + bytes(16384)):
                src.write_bytes(single_page(raw, raw, 0))
                subprocess.run([PQR, "lzo", src, dst, "8192", "8192"], check=True, timeout=5)
                col = pq.ParquetFile(dst).metadata.row_group(0).column(0)
                self.assertEqual(col.compression, "LZO")
                self.assertLess(col.total_compressed_size, col.total_uncompressed_size)
                # One V2 page, required INT64, no level bytes. Parse the
                # first four Compact fields and locate the body from the end.
                start = col.data_page_offset
                page = dst.read_bytes()[start:start + col.total_compressed_size]
                it = iter(page)

                def integer():
                    self.assertEqual(next(it), 0x15)
                    n = 0
                    for shift in range(0, 35, 7):
                        b = next(it)
                        n |= (b & 127) << shift
                        if b < 128:
                            return (n >> 1) ^ -(n & 1)
                    self.fail("invalid i32")

                self.assertEqual(integer(), 3)
                self.assertEqual(integer(), len(raw))
                body = page[-integer():]
                self.assertEqual(integer() & 0xffffffff, zlib.crc32(body))
                self.assertEqual(lzo(body, len(raw)), raw)
                self.assertEqual(decode(dst), raw)
