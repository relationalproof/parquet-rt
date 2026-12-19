"""Wire-level fixtures with expectations from Apache's data/empty_data_pages.md."""
import os
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PQR = Path(os.environ.get("PQR", ROOT / "bazel-bin/cli/pqrt"))
CORPUS = ROOT / ".cache/parquet-testing"


def decode(path):
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "out"
        proc = subprocess.run([PQR, "read", path, out, "1"], capture_output=True, timeout=5)
        if proc.returncode == 1 and proc.stderr and not out.exists():
            raise ValueError(proc.stderr.decode().strip())
        proc.check_returncode()
        return out.read_bytes()


class Pages(unittest.TestCase):
    def test_empty_pages(self):
        for v in (1, 2):
            with self.subTest(version=v):
                path = CORPUS / f"data/empty_data_pages_v{v}.parquet"
                self.assertEqual(decode(path), struct.pack("<3q", 1, 2, 3))

    def test_bad_v2_header(self):
        original = (CORPUS / "data/empty_data_pages_v2.parquet").read_bytes()
        # First V2 page has zero values, nulls, rows, encoding and level lengths.
        self.assertEqual(original[11:23], b"\x15\x00" * 6)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.parquet"
            for offset in range(12, 23, 2):
                with self.subTest(offset=offset):
                    data = bytearray(original)
                    data[offset] = 2
                    path.write_bytes(data)
                    with self.assertRaises(ValueError):
                        decode(path)
