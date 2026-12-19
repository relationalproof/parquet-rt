"""An average speedup must never hide a losing profile or missing sample."""
import csv
import tempfile
import unittest
from pathlib import Path

from bench import CASES, ROUNDS, SAMPLES, WARMUP
from perf.compare import COLUMNS, PROFILES, summary
from perf.report import FILES, section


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
            # A single slower round must show up separately even when
            # the other two rounds dominate the pooled median.
            original = path.read_text()
            lines = original.splitlines()
            rows = list(csv.reader(lines))
            for row in rows[1:]:
                if (row[0], row[1], row[7], row[8], row[10]) == (
                        "default", "8MiB", "rattle", "write", "1"):
                    row[-1] = "20"  # tie
            with path.open("w", newline="") as f:
                csv.writer(f).writerows(rows)
            tied = ("8MiB", "write", "default")
            self.assertNotIn(tied, summary(path)[1])
            self.assertIn(tied, summary(path, round_id=1)[1])
            self.assertNotIn(tied, summary(path, round_id=0)[1])
            with self.assertRaises(ValueError):
                summary(path, round_id=ROUNDS)

            path.write_text("\n".join([lines[0], lines[1].replace(",123,", ",124,"), *lines[2:]]))
            with self.assertRaisesRegex(ValueError, "inconsistent file size"):
                summary(path)
            path.write_text("\n".join(lines[:-1]))
            with self.assertRaisesRegex(ValueError, "missing sample"):
                summary(path)
            path.write_text("\n".join(lines + [lines[-1]]))
            with self.assertRaises(ValueError):
                summary(path)

    def test_published_allocator_samples(self):
        root = Path(__file__).resolve().parents[1]
        report = (root / "reports/allocators.md").read_text()
        for name, title in FILES:
            expected = section(root / "results" / name, title, name == "segments.csv", name == "growth-matrix.csv")
            self.assertIn(expected, report)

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

    def test_fresh_reservation(self):
        import bench
        from conformance.test_pages import PQR
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d, patch.dict(bench.ENGINES, rattle=(PQR, "")):
            raw, normal, grown, decoded = [Path(d) / name for name in ("raw", "normal", "grown", "decoded")]
            for shape in [(0, 1, 5, 2), (17, 2, 7, 3), (2097153, 1, 131072, 16384)]:
                bench.fixture(raw, *shape[:2])
                bench.invoke("rattle", "write", raw, normal, 1, *shape[1:])
                bench.invoke("rattle", "grow-write", raw, grown, 1, *shape[1:])
                bench.same(normal, grown)
                bench.check_layout(grown, shape)
                bench.invoke("rattle", "grow-read", grown, decoded, 1)
                bench.same(raw, decoded)

    def test_growth_diagnostics(self):
        from perf.growth import report
        root = Path(__file__).resolve().parents[1]
        path = root / "results/growth.csv"
        actual = (root / "reports/growth.md").read_text()
        revision = actual.split("/tree/", 1)[1].split(")", 1)[0]
        self.assertEqual(report(path, revision), actual)
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.csv"
            rows = path.read_text().splitlines()
            for changed in (rows[:-1], rows + [rows[1]], rows[:1] + [rows[1] + ",1"] + rows[2:]):
                bad.write_text("\n".join(changed))
                with self.assertRaises(ValueError):
                    report(bad, revision)

    def test_growth_matrix_is_independent(self):
        from perf.compare import Samples
        path = Path(__file__).resolve().parents[1] / "results/allocator-matrix.csv"
        with self.assertRaisesRegex(ValueError, "missing sample"):
            summary(path, growth=True)
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "samples.csv"
            with out.open("w", newline="") as dst, path.open() as src:
                writer = csv.writer(dst)
                reader = csv.reader(src)
                writer.writerow(next(reader))
                for profile, *row in reader:
                    prefix = "" if profile == "reuse" else "grow-"
                    Samples(writer, profile, prefix).writerow(row)
            self.assertEqual(summary(path), summary(out, growth=True))
            with self.assertRaisesRegex(ValueError, "missing sample"):
                summary(out)

    def test_latency_includes_warmup_only_in_worst(self):
        from perf.report import latency
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "times.csv"
            with path.open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["case", "operation", "engine", "profile", "warmup", "ns"])
                for t in range(1, 21):
                    w.writerow(["64MiB", "grow-read", "rattle", "glibc-only", 0, t * 1000000])
                w.writerow(["64MiB", "grow-read", "rattle", "glibc-only", 1, 600000000])
            self.assertIn("| 64MiB | read | rattle | 10.500 | 19.000 | 600.000 |", latency(path))
