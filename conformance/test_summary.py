"""Conventional summary files exchange paths, without resolving them."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import footer, replace_footer
from conformance.test_matrix import run
from conformance.test_pages import PQR


class Summary(unittest.TestCase):
    def test_summary_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            out, arrow, groups = (root / s for s in ("_metadata", "arrow", "groups"))
            table = pa.table({"id": range(10), "items": [["綠", None], None] * 5})
            args, parts, expected = [], [], bytearray()
            for i, name in enumerate(("a/一.parquet", "b/二.parquet")):
                path = root / str(i)
                pq.write_table(table.slice(i, i + 5), path, write_page_index=True, row_group_size=3)
                args.extend([name, path])
                part = pq.read_metadata(path)
                part.set_file_path(name)
                parts.append(part)
                for j in range(part.num_row_groups):
                    expected.extend(struct.pack("<QQ", part.row_group(j).num_rows, len(name.encode())))
                    expected.extend(name.encode())
            pq.write_metadata(table.schema, arrow, metadata_collector=parts)
            run(PQR, "summarize", out, *args)
            self.assertEqual(footer(out.read_bytes()).row_groups, footer(arrow.read_bytes()).row_groups)
            for path in (out, arrow):
                self.assertEqual(pq.read_metadata(path).num_rows, 11)
                run(PQR, "summary-groups", path, groups)
                self.assertEqual(groups.read_bytes(), expected)

    def test_summary_rejections(self):
        with tempfile.TemporaryDirectory() as d:
            src, summary, out = (Path(d) / s for s in ("data", "summary", "out"))
            pq.write_table(pa.table({"a": [1], "b": [2]}), src)
            run(PQR, "summarize", summary, "a", src)
            data = summary.read_bytes()

            def reject(*args):
                result = subprocess.run([PQR, *args], capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 1)
                self.assertFalse(out.exists())

            for path in ("../other", "/abs", "s3://bucket", "x\\y", "a//b", ""):
                reject("summarize", out, path, src)
            for path in ("b", "../escape", None):
                meta = footer(data)
                meta.row_groups[0].columns[0].file_path = path
                summary.write_bytes(replace_footer(data, meta))
                reject("summary-groups", summary, out)
            reject("summary-groups", src, out)
            pq.write_table(pa.table({"c": [1]}), summary)
            reject("summarize", out, "a", src, "b", summary)
