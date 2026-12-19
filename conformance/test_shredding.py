"""Reassemble Apache's shredded Parquet rows and compare their binary records."""
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from conformance.test_pages import CORPUS, PQR

DATA = CORPUS / "shredded_variant"
CASES = [c for c in json.loads((DATA / "cases.json").read_bytes()) if "parquet_file" in c]


def records(case):
    names = case.get("variant_files", [case.get("variant_file")])
    return [(DATA / name).read_bytes() if name else b"" for name in names]


def transport(values):
    return b"".join(struct.pack("<Q", len(v)) + v for v in values)


class Shredding(unittest.TestCase):
    def check(self, src, expected, cmd="variants", path=("var",)):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "records"
            p = subprocess.run([PQR, cmd, src, out, *path], capture_output=True, timeout=5)
            if isinstance(expected, str):
                self.assertEqual(p.returncode, 1)
                self.assertIn(expected.encode(), p.stderr)
                self.assertFalse(out.exists())
            else:
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertEqual(out.read_bytes(), transport(expected))

    def test_shredded_records(self):
        valid = [c for c in CASES if "error_message" not in c and "INVALID" not in c["parquet_file"]]
        self.assertEqual(len(valid), 124)
        with tempfile.TemporaryDirectory() as d:
            for c in valid:
                src = DATA / c["parquet_file"]
                with self.subTest(case=src.name):
                    self.check(src, records(c))
                    dst = Path(d) / "dict"
                    subprocess.run([PQR, "physical-dict", src, dst], check=True, timeout=5)
                    self.check(dst, records(c))

    def test_shredded_rejections(self):
        errors = {40: "conflicting value", 42: "conflicting value", 87: "expected Variant object",
                  127: "unsupported shredded type", 128: "expected Variant object",
                  137: "unsupported shredded type"}
        self.assertEqual({c["case_number"] for c in CASES if "error_message" in c}, errors.keys())
        for c in CASES:
            if "error_message" in c:
                for cmd in ("variants", "variants-compatible"):
                    self.check(DATA / c["parquet_file"], errors[c["case_number"]], cmd)

    def test_shredded_recovery(self):
        recovered = [c for c in CASES if "INVALID" in c["parquet_file"]]
        self.assertEqual(len(recovered), 7)
        for c in recovered:
            src = DATA / c["parquet_file"]
            error = {43: "duplicate shredded", 125: "duplicate shredded", 84: "expected required"}
            self.check(src, error.get(c["case_number"], "invalid Variant value layout"))
            self.check(src, records(c), "variants-compatible")
        successful = [v for c in CASES if "error_message" not in c for v in records(c)]
        self.assertEqual((len(successful), successful.count(b"")), (138, 1))
