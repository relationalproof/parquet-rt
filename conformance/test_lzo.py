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
