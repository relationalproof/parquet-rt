"""An average speedup must never hide a losing profile or missing sample."""
import csv
import tempfile
import unittest
from pathlib import Path

from bench import CASES, ROUNDS, SAMPLES, WARMUP
from perf.compare import COLUMNS, PROFILES, summary


class Acceptance(unittest.TestCase):
    def test_every_profile_required(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "samples.csv"
            with path.open("w", newline="") as dst:
                w = csv.writer(dst)
                w.writerow(COLUMNS)
                for profile in PROFILES:
                    for name, shape in CASES.items():
                        for op in ("read", "write"):
                            command = "reuse-" + op if profile == "reuse" else op
                            for engine in ("rattle", "typed"):
                                ns = 20 if engine == "typed" else 10
                                if (engine, profile, name, op) == ("rattle", "glibc-only", "64MiB", "write"):
                                    ns = 21
                                for run in range(ROUNDS):
                                    for i in range(WARMUP + SAMPLES):
                                        w.writerow([profile, name, *shape, 0, engine, command, 123,
                                                    run, i, int(i < WARMUP), ns])
            self.assertEqual(summary(path)[1], [("64MiB", "write", "glibc-only")])
            lines = path.read_text().splitlines()
            path.write_text("\n".join([lines[0], lines[1].replace(",123,", ",124,"), *lines[2:]]))
            with self.assertRaisesRegex(ValueError, "inconsistent file size"):
                summary(path)
            path.write_text("\n".join(lines[:-1]))
            with self.assertRaises(KeyError):
                summary(path)
            path.write_text("\n".join(lines + [lines[-1]]))
            with self.assertRaises(ValueError):
                summary(path)

    def test_published_allocator_samples(self):
        root = Path(__file__).resolve().parents[1]
        for name, segmented in (("allocator-matrix.csv", False), ("segments.csv", True)):
            table, misses = summary(root / "results" / name, segmented)
            report = (root / "reports/allocators.md").read_text()
            self.assertIn(table, report)
            total = len(CASES) * 2 * (len(PROFILES) - int(segmented))
            self.assertIn(f"Rattle leads in {total - len(misses)} of {total} comparisons.", report)

    def test_segmented_outputs(self):
        import bench
        from conformance.test_pages import PQR
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d, patch.dict(bench.ENGINES, rattle=(PQR, "")):
            folder = Path(d)
            for shape in [(0, 2, 3, 2), (524293, 2, 131072, 16384)]:
                raw, standard, segmented = (folder / name for name in ("raw", "standard", "seg"))
                bench.fixture(raw, *shape[:2])
                for engine in ("rattle", "typed"):
                    bench.invoke(engine, "write", raw, standard, 1, *shape[1:])
                    bench.invoke(engine, "seg-write", raw, segmented, 1, *shape[1:])
                    bench.same(standard, segmented)
                    bench.check_layout(segmented, shape)
                    for decoder in ("rattle", "typed"):
                        output = folder / "decoded"
                        bench.invoke(decoder, "seg-read", segmented, output, 1)
                        bench.same(raw, output)
