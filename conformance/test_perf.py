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
            path.write_text("\n".join(lines[:-1]))
            with self.assertRaises(KeyError):
                summary(path)
            path.write_text("\n".join(lines + [lines[-1]]))
            with self.assertRaises(ValueError):
                summary(path)

    def test_published_allocator_samples(self):
        root = Path(__file__).resolve().parents[1]
        table, _ = summary(root / "results/allocator-matrix.csv")
        self.assertIn(table, (root / "reports/allocators.md").read_text())
