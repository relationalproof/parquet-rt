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

    def test_float_archive(self):
        self.check_archive("floats", "ea9bbd1446c31b7dece3dc37fcaf2ce058395cdf", False)

    def test_nullable_float_archive(self):
        self.check_archive("nullable-floats", "3ee2baa88ffdb0dcec25eb059e9c6be09323fa35", True)

    def test_binary_archive(self):
        self.check_archive("binary", "284c54619b08dec498f6d3e7a66845296304f964", True, blobs=True)

    def test_binary_repeat_archive(self):
        self.check_archive("binary-repeat", "284c54619b08dec498f6d3e7a66845296304f964", True, blobs=True)
        self.check_repeat("binary", mixed=False)

    def test_mixed_binary_archive(self):
        self.check_archive("binary-mixed", "b5cde996f4c3a181ca4b4029ae3f56e4e4c9998c", True, blobs=True, mixed=True)

    def test_mixed_binary_repeat_archive(self):
        self.check_archive("binary-mixed-repeat", "b5cde996f4c3a181ca4b4029ae3f56e4e4c9998c", True, blobs=True, mixed=True)
        self.check_repeat("binary-mixed", mixed=True)

    def check_repeat(self, name, mixed):
        root = Path(__file__).resolve().parents[1] / "results"
        samples, sizes, cpu = floats.load(root/f"{name}.csv", nullable=True, blobs=True, mixed=mixed)
        again, repeat_sizes, repeat_cpu = floats.load(root/f"{name}-repeat.csv", nullable=True, blobs=True, mixed=mixed)
        self.assertEqual((sizes, cpu), (repeat_sizes, repeat_cpu))
        self.assertNotEqual(samples, again)
        with self.assertRaisesRegex(ValueError, "invalid sample"):
            floats.load(root/f"{name}.csv", nullable=True, blobs=True, mixed=not mixed)

    def check_archive(self, name, revision, nullable, blobs=False, mixed=False):
        root = Path(__file__).resolve().parents[1]
        path = root/f"results/{name}.csv"
        text, losses = floats.report(path, revision, nullable, blobs, mixed)
        self.assertEqual((root/f"reports/{name}.md").read_text(), text)
        with self.assertRaisesRegex(ValueError, "header"):
            floats.load(path, not nullable)
        self.assertEqual(losses, 2 if mixed else 0)
        with tempfile.TemporaryDirectory() as tmp:
            changed = Path(tmp)/"timings"
            rows = list(csv.reader(path.read_text().splitlines()))
            self.assertEqual(len(rows), 1 + 128*2*bench.ROUNDS)
            errors = [("type", "FIXED_LEN_BYTE_ARRAY" if blobs else "DOUBLE"), ("input", "prefix" if mixed else "periodic"),
                      ("command", floats.command("reuse", "read", nullable, blobs)),
                      ("rows", "1"), ("file_bytes", "12"), ("compressed", "1"),
                      ("sample_0_ns", "0"), ("cpu", "2")]
            if nullable:
                errors.append(("page_rows", "512"))
            for field, value in errors:
                row = rows[1].copy()
                row[rows[0].index(field)] = value
                with changed.open("w", newline="") as f:
                    csv.writer(f).writerows([rows[0], row, *rows[2:]])
                with self.subTest(field=field), self.assertRaises(ValueError):
                    floats.load(changed, nullable, blobs, mixed)
            for invalid in (rows[:-1], rows + [rows[1]]):
                with changed.open("w", newline="") as f:
                    csv.writer(f).writerows(invalid)
                with self.assertRaises(ValueError):
                    floats.load(changed, nullable, blobs, mixed)

    def test_nullable_float_interop(self):
        rows, page = 16711, 8192
        with tempfile.TemporaryDirectory() as tmp:
            src, dst, back = (Path(tmp)/name for name in ("input", "file", "back"))
            for case in floats.CASES:
                kind, shape, enc, codec = case
                raw = floats.seed(src, kind, shape, rows, nullable=True)
                for writer in (PQR, RS):
                    with self.subTest(case=case, writer=writer):
                        run(writer, "fp-nullable-reuse-write", src, dst, "2", kind, enc, codec, str(page))
                        floats.layout(dst, case, rows, raw, page)
                        for reader in (PQR, RS):
                            run(reader, "fp-nullable-reuse-read", dst, back, "2", kind)
                            self.assertEqual(back.read_bytes(), raw)

    def test_nullable_float_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp)/"input", Path(tmp)/"file"
            case = "FLOAT", "random", "split", "none"
            raw = floats.seed(src, "FLOAT", "random", 4097, nullable=True)
            run(PQR, "fp-nullable-write", src, dst, "1", "FLOAT", "split", "none", "512")
            self.assertEqual(floats.layout(dst, case, 4097, raw, 512), 0)
            with self.assertRaisesRegex(ValueError, "header"):
                floats.layout(dst, case, 4097, raw, 513)
            with self.assertRaisesRegex(ValueError, "definitions"):
                floats.layout(dst, case, 4097, raw[:512][::-1]+raw[512:], 512)
            with self.assertRaisesRegex(ValueError, "schema"):
                floats.layout(dst, case, 4097, raw)
