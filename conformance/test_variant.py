"""The binary Variant corpus is independent of physical Parquet rewrites."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import pyarrow.parquet as pq

from conformance.test_pages import CORPUS, PQR

BAD_VARIANTS = {p.relative_to(CORPUS).as_posix() for p in (CORPUS / "bad_data/variants").glob("*.parquet")}


class Variant(unittest.TestCase):
    def test_binary_variants(self):
        records = sorted((CORPUS / "shredded_variant").glob("*.variant.bin"))
        self.assertEqual(len(records), 137)
        for path in records:
            with self.subTest(record=path.name):
                subprocess.run([PQR, "variant", path], check=True, timeout=5)

    def test_malformed_variants(self):
        self.assertEqual(len(BAD_VARIANTS), 14)
        with tempfile.TemporaryDirectory() as d:
            m, v = Path(d) / "metadata", Path(d) / "value"
            for name in sorted(BAD_VARIANTS):
                # The fixtures contain two ordinary binary columns without a
                # Variant annotation. Extract each independently before validation.
                src, dst = CORPUS / name, Path(d) / "out"
                original = pq.read_table(src)
                subprocess.run([PQR, "physical", src, dst], check=True, timeout=5)
                rewritten = pq.read_table(dst)
                self.assertTrue(rewritten.equals(original), name)
                row = rewritten.to_pylist()[0]
                m.write_bytes(row["metadata"])
                v.write_bytes(row["value"])
                p = subprocess.run([PQR, "variant-parts", m, v], capture_output=True, timeout=5)
                self.assertEqual(p.returncode, 1, name)
                self.assertTrue(p.stderr, name)
