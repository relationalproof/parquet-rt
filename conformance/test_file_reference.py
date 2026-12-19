"""Validate FILE values across optional groups, lists and maps."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import footer, replace_footer, spec
from conformance.test_matrix import run
from conformance.test_pages import CORPUS, PQR


def entries(src, dst, *path):
    dst.unlink(missing_ok=True)
    p = subprocess.run([PQR, "file-entries", src, dst, *path], capture_output=True, timeout=5)
    if p.returncode == 1 and not dst.exists():
        raise ValueError(p.stderr.decode().strip())
    p.check_returncode()
    with dst.open("rb") as f:
        def word():
            n, = struct.unpack("<Q", f.read(8))
            return None if n == 2**64 - 1 else n

        def binary():
            n = word()
            return None if n is None else f.read(n)

        result = []
        while item := f.read(3):
            rep, definition, present = item
            fields = {}
            if present:
                fields.update(offset=word(), size=word())
                for key in ("uri", "content_type", "checksum"):
                    value = binary()
                    fields[key] = None if value is None else value.decode()
                fields["inline"] = binary()
            result.append((rep, definition, {k: v for k, v in fields.items() if v is not None} if present else None))
        return result


def annotated(table, src):
    pq.write_table(table, src, row_group_size=2, data_page_version="2.0")
    data = src.read_bytes()
    meta = footer(data)
    meta.schema[1].logicalType = spec.LogicalType(FILE=spec.FileType())
    src.write_bytes(replace_footer(data, meta))


class References(unittest.TestCase):
    def test_file_references(self):
        with tempfile.TemporaryDirectory() as d:
            out, back = Path(d) / "out", Path(d) / "back"
            src = CORPUS / "data/file_reference.parquet"
            data = src.read_bytes()
            meta = footer(data)
            meta.schema[2].logicalType = None
            # PyArrow sees an ordinary struct after removing the FILE label.
            table = pq.ParquetFile(pa.BufferReader(replace_footer(data, meta))).read(use_threads=False)
            expected = [(0, int(row is not None), None if row is None else
                         {k: v for k, v in row.items() if v is not None}) for row in table["file"].to_pylist()]
            self.assertEqual(entries(src, out, "file"), expected)
            for mode in ("physical-properties", "physical-indexed"):
                run(PQR, mode, src, back)
                self.assertEqual(entries(back, out, "file"), expected)
            with self.assertRaisesRegex(ValueError, "unknown FILE"):
                entries(src, out, "id")

    def test_file_levels(self):
        src = CORPUS / "data/file_reference_shapes.parquet"
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "out"
            self.assertEqual(entries(src, out, "inline_file")[2], (0, 1, {"inline": b""}))
            self.assertEqual(entries(src, out, "required_file")[0], (0, 0, {"inline": b"hello"}))
            self.assertEqual(entries(src, out, "reordered_file")[0][2]["size"], 1024)
            files = entries(src, out, "attachments", "list", "element")
            self.assertEqual([(r, d) for r, d, _ in files], [(0, 3), (1, 2), (1, 3), (0, 1), (0, 0)])
            self.assertEqual(files[0][2]["inline"], b"hello")
            self.assertIsNone(files[1][2])
            self.assertEqual(files[2][2]["uri"], "s3://bucket/report.pdf")
            values = entries(src, out, "renditions", "key_value", "value")
            self.assertEqual(values[0][2]["size"], 100)
            self.assertEqual(values[1:], [(1, 2, None), (0, 1, None), (0, 0, None)])

    def test_file_constraints(self):
        typ = pa.struct([("size", pa.int64()), ("uri", pa.string()), ("offset", pa.int64()),
                         ("inline", pa.binary()), ("checksum", pa.string())])
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "input", Path(d) / "out"
            valid = [None, {"uri": "x"}, {"uri": "y", "size": 0}, {"inline": b"", "checksum": ""},
                     {"inline": b"a", "uri": "z", "size": 1, "offset": 5}]
            annotated(pa.table({"f": pa.array(valid, typ)}), src)
            valid[3].pop("checksum")
            self.assertEqual([r for _, _, r in entries(src, out, "f")], valid)
            for invalid, error in [
                ({}, "missing FILE source"), ({"uri": ""}, "missing FILE source"),
                ({"uri": "x", "offset": 0}, "offset without size"),
                ({"inline": b"a", "size": 1}, "range without URI"),
                ({"inline": b"x", "offset": 1, "size": 1}, "range without URI"),
                ({"uri": "x", "size": -1}, "negative FILE range"),
                ({"uri": "x", "offset": -1, "size": 1}, "negative FILE range"),
            ]:
                with self.subTest(value=invalid), self.assertRaisesRegex(ValueError, error):
                    annotated(pa.table({"f": pa.array([invalid], typ)}), src)
                    entries(src, out, "f")

    def test_file_locator_combinations(self):
        # Cross every presence combination, treating zero offsets and lengths
        # and empty inline bytes as present.
        typ = pa.struct([("uri", pa.string()), ("inline", pa.binary()),
                         ("offset", pa.int64()), ("size", pa.int64())])
        fields = (("uri", "local"), ("inline", b""), ("offset", 0), ("size", 0))
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "in", Path(d) / "out"
            for mask in range(16):
                row = {key: value for i, (key, value) in enumerate(fields) if mask & (1 << i)}
                with self.subTest(row=row):
                    annotated(pa.table({"f": pa.array([row], typ)}), src)
                    # Whole URI, inline only, both, prefix and explicit ranges.
                    if mask in (1, 2, 3, 9, 11, 13, 15):
                        self.assertEqual(entries(src, out, "f"), [(0, 1, row)])
                    else:
                        with self.assertRaises(ValueError):
                            entries(src, out, "f")

    def test_file_parent_consistency(self):
        from conformance.idl import parse
        with tempfile.TemporaryDirectory() as d:
            src, plain, out = [Path(d) / name for name in ("in", "plain", "out")]
            typ = pa.struct([("uri", pa.string()), ("inline", pa.binary())])
            annotated(pa.table({"f": pa.array([{"uri": "abc"}, None], typ)}), src)
            run(PQR, "physical-v2", src, plain)
            data = bytearray(plain.read_bytes())
            meta = footer(data)
            col = meta.row_groups[0].columns[1].meta_data
            pos = col.data_page_offset
            header, n = parse(spec.PageHeader, data[pos:])
            page = header.data_page_header_v2
            self.assertEqual((page.num_values, page.num_nulls, page.definition_levels_byte_length), (2, 2, 3))
            # Both children still have the right number of null values, but
            # inline now claims the first parent was absent instead of present.
            self.assertEqual(data[pos+n:pos+n+3], bytes([3, 1, 0]))
            data[pos+n+1] = 0
            plain.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "inconsistent FILE parent"):
                entries(plain, out, "f")
