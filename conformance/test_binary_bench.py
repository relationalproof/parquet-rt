"""Byte-exact exchange of optional binary values with arrow-rs typed columns."""
from pathlib import Path
import tempfile
import unittest

from conformance.test_matrix import PQR, RS, run
from perf import binary, floats


class BinaryBench(unittest.TestCase):
    def test_binary_v2_interop(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst, back = (Path(tmp)/name for name in ("seed", "file", "back"))
            rows, page = 16507, 8192
            for case in binary.CASES:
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
