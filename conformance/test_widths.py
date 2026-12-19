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
        with self.assertRaisesRegex(ValueError, "missing sample"):
            summary(ROOT / "results/widths.csv", cases=WIDTHS, matrix=True)

    def test_published_widths(self):
        from perf.report import widths
        path = ROOT / "results/widths.csv"
        report = widths(path, "aa6739e16dedc0879ea4f9c55cc3b106f1f1d14d", "Ryzen AI MAX+ 395")
        self.assertEqual((ROOT / "reports/widths.md").read_text(), report)
        with self.assertRaisesRegex(ValueError, "invalid sample"):
            summary(path)

    def test_matrix_readers(self):
        import subprocess
        import tempfile

        import pyarrow as pa
        import pyarrow.parquet as pq

        import bench
        from conformance.test_pages import PQR
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as d, patch.dict(bench.ENGINES, rattle=(PQR, "")):
            raw, src, out = [Path(d) / s for s in ("raw", "input", "output")]
            for shape in ((0, 2, 2, 1), (39, 32, 11, 3), (147, 128, 147, 128)):
                bench.fixture(raw, *shape[:2])
                for writer in ("typed", "rattle"):
                    bench.invoke(writer, "write", raw, src, 1, *shape[1:])
                    for reader in ("typed", "rattle"):
                        for command in ("matrix-read", "reuse-matrix-read"):
                            bench.invoke(reader, command, src, out, 2)
                            bench.same(raw, out)
            schema = pa.schema([pa.field("a", pa.int32(), nullable=False),
                                pa.field("b", pa.int64(), nullable=False)])
            values = list(range(-37, 45))
            table = pa.Table.from_arrays([values, values[::-1]], schema=schema)
            pq.write_table(table, src, row_group_size=17, compression="snappy", data_page_version="2.0")
            bench.invoke("rattle", "matrix-read", src, out, 1)
            self.assertEqual(out.read_bytes(), b"".join(v.to_bytes(8, "little", signed=True)
                                                       for v in values + values[::-1]))
            pq.write_table(pa.table({"x": [3, None]}), src)
            p = subprocess.run([PQR, "matrix-read", src, out, "1"], capture_output=True)
            self.assertEqual(p.returncode, 1)
            self.assertIn(b"expected required matrix columns", p.stderr)

    def test_matrix_metadata_errors(self):
        import subprocess
        import tempfile

        import bench
        from conformance.idl import footer, replace_footer
        from conformance.test_pages import PQR

        with tempfile.TemporaryDirectory() as folder:
            raw, src, dst = [Path(folder) / k for k in ("input", "source", "output")]
            bench.fixture(raw, 37, 2)
            bench.invoke("typed", "write", raw, src, 1, 2, 16, 7)
            original = src.read_bytes()
            for error in ("group", "table", "columns", "cells"):
                meta = footer(original)
                if error == "group":
                    meta.row_groups[-1].num_rows -= 1
                elif error == "table":
                    meta.num_rows += 1
                elif error == "columns":
                    meta.row_groups[-1].columns.pop()
                else:
                    meta.num_rows = 1 << 30
                src.write_bytes(replace_footer(original, meta))
                p = subprocess.run([PQR, "matrix-read", src, dst, "1"], capture_output=True, timeout=5)
                self.assertEqual(p.returncode, 1, error)
                self.assertTrue(p.stderr)
                self.assertFalse(dst.exists())

    def test_published_matrix(self):
        from perf.report import widths
        path = ROOT / "results/matrix.csv"
        actual = widths(path, "a377592356816c848098c425f466b6bad2b73c76", "Ryzen AI MAX+ 395", matrix=True)
        self.assertEqual((ROOT / "reports/matrix.md").read_text(), actual)
        with self.assertRaisesRegex(ValueError, "missing sample"):
            summary(path, cases=WIDTHS)
