"""Cross-check the timed UINT64 APIs on the same indexed pages."""
from pathlib import Path
import subprocess
import tempfile
import unittest

import bench
from conformance.test_pages import PQR
from perf import scan


class ScanBench(unittest.TestCase):
    def test_scan_interop(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp)/"file", Path(tmp)/"output"
            for case in scan.FILES:
                scan.fixture(src, case)
                for query, bounds in scan.RANGES.items():
                    counts, expected = scan.expected(case[0], query)
                    self.assertEqual(counts[0] + counts[1], 64)
                    self.assertEqual(counts[2], {"absent": 0, "narrow": 2048, "half": 131072}[query])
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
