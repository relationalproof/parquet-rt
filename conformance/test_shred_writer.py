"""Check inferred Variant columns through the Apache IDL and PyArrow."""
from pathlib import Path
import subprocess
import tempfile
import unittest

import pyarrow.parquet as pq

from conformance.idl import footer
from conformance.test_pages import PQR
from conformance.test_shredding import CASES, DATA, records, transport


def run(cmd, src, dst):
    subprocess.run([PQR, cmd, src, dst, "var"], check=True, timeout=5)


class ShredWriter(unittest.TestCase):
    def test_shred_scalars(self):
        cases = [c for c in CASES if c["test"] == "testShreddedVariantPrimitives"]
        self.assertEqual(len(cases), 34)
        with tempfile.TemporaryDirectory() as d:
            flat, dst, back = [Path(d) / s for s in ("flat", "out", "back")]
            for c in cases:
                src = DATA / c["parquet_file"]
                with self.subTest(case=src.name):
                    # Remove all typed fields before inferring a new schema.
                    run("unshred", src, flat)
                    run("shred", flat, dst)
                    schema = footer(dst.read_bytes()).schema
                    self.assertEqual([(f.name, f.repetition_type) for f in schema[2:]],
                                     [("metadata", 0), ("value", 1), ("typed_value", 1)])
                    reference = pq.ParquetFile(src).read().column(1).combine_chunks()
                    actual = pq.ParquetFile(dst).read().column(0).combine_chunks()
                    for key in ("metadata", "value", "typed_value"):
                        self.assertTrue(actual.field(key).equals(reference.field(key)), key)
                    run("variants", dst, back)
                    self.assertEqual(back.read_bytes(), transport(records(c)))
