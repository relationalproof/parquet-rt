"""Cross-check the timed UINT64 APIs on the same indexed pages."""
import csv
from pathlib import Path
import subprocess
import tempfile
import unittest

import bench
from conformance.test_pages import PQR
from perf import scan


class ScanBench(unittest.TestCase):
    def test_scan_interop(self):
        self.interop(scan.FILES, (0, 2048, 131072))

    def test_list_scan_interop(self):
        self.interop(scan.LIST_FILES, (0, 2304, 147456))

    def interop(self, files, hits):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp)/"file", Path(tmp)/"output"
            for case in files:
                scan.fixture(src, case)
                for query, bounds in scan.RANGES.items():
                    counts, expected = scan.expected(case[0], query)
                    self.assertEqual(counts[0] + counts[1], 64)
                    self.assertEqual(counts[2], dict(zip(scan.RANGES, hits))[query])
                    for profile in ("default", "reuse"):
                        for exe in (PQR, bench.RS):
                            with self.subTest(case=case, query=query, profile=profile, exe=exe):
                                out.unlink(missing_ok=True)
                                times = subprocess.check_output(
                                    [exe, scan.command(profile), src, out, "2", *map(str, bounds)],
                                    text=True, timeout=10).splitlines()
                                self.assertEqual(len(times), 2)
                                self.assertTrue(all(int(t) > 0 for t in times))
                                self.assertEqual(out.read_bytes(), expected)

    def test_scan_archive(self):
        revision = "51ae97c0764fc080450ff6e31b5c492b545a9414"
        runs = []
        for name, expected_losses in (("uint-scan", 0), ("uint-scan-repeat", 0)):
            src = bench.ROOT / "results" / (name + ".csv")
            runs.append(scan.load(src))
            report, losses = scan.report(src, revision)
            self.assertEqual(report, (bench.ROOT / "reports" / (name + ".md")).read_text())
            self.assertEqual(losses, expected_losses)
        self.assertEqual(runs[0][1:], runs[1][1:])
        self.assertNotEqual(runs[0][0], runs[1][0])

    def test_list_scan_archive(self):
        revision = "8f1d93a997da95e3ab8f36a81531f6cfade39482"
        runs = []
        for name, expected_losses in (("list-scan", 61), ("list-scan-repeat", 60)):
            src = bench.ROOT / "results" / (name + ".csv")
            runs.append(scan.load(src, lists=True))
            report, losses = scan.report(src, revision, lists=True)
            self.assertEqual(report, (bench.ROOT / "reports" / (name + ".md")).read_text())
            self.assertEqual(losses, expected_losses)
            with self.assertRaises(ValueError):
                scan.load(src)
        self.assertEqual(runs[0][1:], runs[1][1:])
        self.assertNotEqual(runs[0][0], runs[1][0])

    def test_scan_archive_guardrails(self):
        src = bench.ROOT / "results" / "uint-scan.csv"
        with src.open(newline="") as f:
            rows = list(csv.reader(f))
        self.assertEqual(len(rows), 1 + 96*2*bench.ROUNDS)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"edited.csv"
            def reject(edited):
                with path.open("w", newline="") as f:
                    csv.writer(f).writerows(edited)
                with self.assertRaises(ValueError):
                    scan.load(path)
            reject(rows[1:])
            reject(rows[:-1])
            reject([*rows, rows[1]])
            for field, value in (("low", "1"), ("page_rows", "128"), ("hits", "10"),
                                 ("decoded", "1"), ("sha256", "00"*32), ("cpu", "0"),
                                 ("command", scan.command("reuse")), ("sample_0_ns", "0")):
                with self.subTest(field=field):
                    changed = rows[1].copy()
                    changed[rows[0].index(field)] = value
                    reject([rows[0], changed, *rows[2:]])
