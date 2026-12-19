"""Validate typed floating-point benchmark results bit for bit."""
import csv
from pathlib import Path
import tempfile
import unittest

import bench
from conformance.test_matrix import PQR, RS, run
from perf import floats


class FloatBench(unittest.TestCase):
    def test_float_v2_interop(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst, back = (Path(tmp)/name for name in ("input", "file", "back"))
            for case in floats.CASES:
                kind, shape, enc, codec = case
                rows = 4123
                raw = floats.seed(src, kind, shape, rows)
                for writer in (PQR, RS):
                    with self.subTest(case=case, writer=writer):
                        run(writer, "fp-reuse-write", src, dst, "2", kind, enc, codec)
                        floats.layout(dst, case, rows, raw)
                        for reader in (PQR, RS):
                            run(reader, "fp-reuse-read", dst, back, "2", kind)
                            self.assertEqual(back.read_bytes(), raw)

    def test_float_layout_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = (Path(tmp)/name for name in ("input", "file"))
            case = "DOUBLE", "periodic", "split", "snappy"
            kind, shape, enc, codec = case
            raw = floats.seed(src, kind, shape, 2048)
            for writer in (PQR, RS):
                run(writer, "fp-write", src, dst, "1", kind, enc, codec)
                self.assertEqual(floats.layout(dst, case, 2048, raw), 1)
                for wrong in (("FLOAT", shape, enc, codec), (kind, shape, "plain", codec),
                              (kind, shape, enc, "none")):
                    with self.assertRaises(ValueError):
                        floats.layout(dst, wrong, 2048, raw)
                with self.assertRaisesRegex(ValueError, "wrong value bytes"):
                    floats.layout(dst, case, 2048, raw[::-1])

    def test_float_strict_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"timings"
            with path.open("w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(floats.HEADER)
                for case in floats.CASES:
                    for profile in floats.PROFILES:
                        for op in floats.OPS:
                            tie = case == floats.CASES[-1] and profile == "reuse" and op == "read"
                            for engine in floats.ENGINES:
                                elapsed = 10 if engine == "rattle" or tie else 20
                                for run in range(bench.ROUNDS):
                                    writer.writerow([*case, floats.ROWS, 1, "processor", profile, engine,
                                                     floats.command(profile, op), 256, int(case[-1]=="snappy"),
                                                     run, *([999]*bench.WARMUP), *([elapsed]*bench.SAMPLES)])
            text, losses = floats.report(path, "test")
            self.assertEqual(losses, 1)
            self.assertIn("127/128", text)
            self.assertIn("2.000×", text)
