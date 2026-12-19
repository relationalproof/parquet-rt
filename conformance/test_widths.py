"""Keep the fixed-payload comparison separate from the dense matrix."""
from pathlib import Path
import unittest

from perf.compare import WIDTHS, summary

ROOT = Path(__file__).resolve().parents[1]


class Widths(unittest.TestCase):
    def test_width_matrix(self):
        self.assertEqual({2, 8, 32, 128}, {s[1] for s in WIDTHS.values()})
        for rows, columns, group, page in WIDTHS.values():
            self.assertEqual(rows*columns*8, 8 << 20)
            self.assertEqual((rows % group, group % page), (0, 0))
            self.assertEqual(rows//group*columns, 128)
            self.assertEqual(rows//page*columns, 1024)
        with self.assertRaisesRegex(ValueError, "invalid sample"):
            summary(ROOT / "results/allocator-matrix.csv", cases=WIDTHS)
