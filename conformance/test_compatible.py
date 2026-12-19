"""The opt-in physical reader must expose every repair and retain values."""
from pathlib import Path
import subprocess
import tempfile
import unittest

import pyarrow.parquet as pq

from conformance.test_pages import PQR, CORPUS

COMPATIBLE = {"data/int32_with_uuid_logical_type.parquet", "data/flba12_timestamp.parquet",
              "data/repeated_no_annotation.parquet"}


class Compatible(unittest.TestCase):
    def test_physical_compatibility(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "out"
            for name in sorted(COMPATIBLE):
                src = CORPUS / name
                with self.subTest(name=name):
                    proc = subprocess.run([PQR, "physical", src, dst], capture_output=True, timeout=5)
                    self.assertEqual(proc.returncode, 1)
                    self.assertFalse(dst.exists())
                    repair = subprocess.check_output(
                        [PQR, "physical-compatible", src, dst], text=True, timeout=5).strip()
                    result = pq.read_table(dst)
                    if "flba12" in name:
                        self.assertEqual(repair, "3 false")
                        # Apache data/flba12_timestamp.md gives seconds. Preserve
                        # all 96 signed bits, including nanoseconds outside i64.
                        seconds = [0, 1, -1, 9223372036, 253402300799, -62135596800]
                        for unit, scale in zip(("millis", "micros", "nanos"), (10**3, 10**6, 10**9)):
                            values = result[f"timestamp_{unit}"].to_pylist()
                            self.assertEqual(values, [(s * scale).to_bytes(12, "little", signed=True)
                                                      for s in seconds])
                    elif "uuid" in name:
                        self.assertEqual(repair, "1 false")
                        self.assertEqual(result.to_pydict(), {"int32_uuid": list(range(10))})
                        self.assertIsNone(pq.ParquetFile(dst).metadata.row_group(0).column(0).statistics)
                    else:
                        self.assertEqual(repair, "0 true")
                        self.assertEqual(result.num_rows, 6)
                        self.assertTrue(result.equals(pq.ParquetFile(src).read()))
                    dst.unlink()

    def test_compatibility_boundaries(self):
        from conformance.test_wire import ONE
        with tempfile.TemporaryDirectory() as folder:
            src, dst = Path(folder) / "in", Path(folder) / "out"
            src.write_bytes(ONE)
            result = subprocess.check_output([PQR, "physical-compatible", src, dst], text=True, timeout=5)
            self.assertEqual(result.strip(), "0 false")
            self.assertEqual(dst.read_bytes(), ONE)
            dst.unlink()
            # Never repair nonzero row mismatches or invalid physical types.
            for offset, value in ((54, 4), (45, 18)):
                broken = bytearray(ONE)
                broken[offset] = value
                src.write_bytes(broken)
                result = subprocess.run([PQR, "physical-compatible", src, dst], capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 1)
                self.assertFalse(dst.exists())
