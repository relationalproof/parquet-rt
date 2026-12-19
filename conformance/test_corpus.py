"""Account for every complete file in the pinned upstream corpus.

A rejection is not evidence that the underlying feature is implemented.
The integer and physical paths have separate value oracles.
"""
from functools import cache
import subprocess
import tempfile
import unittest
from pathlib import Path

from conformance.test_pages import PQR, CORPUS
from conformance.test_physical import PHYSICAL
from conformance.test_variant import BAD_VARIANTS

GOLDEN = {
    "data/page_v2_empty_compressed.parquet",
    "data/column_chunk_key_value_metadata.parquet",
    "data/delta_binary_packed.parquet",
    "data/empty_data_pages_v1.parquet",
    "data/empty_data_pages_v2.parquet",
    "data/datapage_v1-uncompressed-checksum.parquet",
    "data/datapage_v1-snappy-compressed-checksum.parquet",
    "data/dict-page-offset-zero.parquet",
    "data/int32_with_null_pages.parquet",
}
BAD_CRC = "data/datapage_v1-corrupt-checksum.parquet"


# An ordinary binary column may contain an invalid logical payload. Retain
# this distinction in the report, including upstream negative test inputs.
STRUCTURAL = BAD_VARIANTS | {
    "bad_data/ARROW-GH-43605.parquet",
    "data/file_reference.parquet",
    "data/file_reference_shapes.parquet",
    "data/finite_vector_v1.parquet",
    "data/finite_vector_v2.parquet",
    "data/incorrect_map_schema.parquet",
    "data/empty_data_pages_v1.parquet",
    "data/empty_data_pages_v2.parquet",
}
PHYSICAL_CRC = "data/rle-dict-uncompressed-corrupt-checksum.parquet"


@cache
def scan(physical=False):
    allowed = (PHYSICAL | STRUCTURAL) if physical else GOLDEN
    command = "physical" if physical else "inspect"
    files = sorted(p for p in CORPUS.rglob("*") if p.name.endswith((".parquet", ".parquet.encrypted")))
    if len(files) != 261:
        raise AssertionError(f"expected 261 pinned files, found {len(files)}")
    results = {}
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "out"
        for path in files:
            name = path.relative_to(CORPUS).as_posix()
            proc = subprocess.run([PQR, command, path, out], capture_output=True, timeout=5)
            if proc.returncode == 0:
                if name not in allowed or not out.is_file():
                    raise AssertionError(f"{name}: add a golden test before accepting this file")
                out.unlink()
                results[name] = "decoded"
            elif proc.returncode == 1 and proc.stderr and not out.exists():
                error = proc.stderr.decode().strip()
                crc = name == BAD_CRC or (physical and name == PHYSICAL_CRC)
                if name in allowed or (crc and error != "page checksum mismatch"):
                    raise AssertionError(f"{name}: {error}")
                results[name] = error
            else:
                raise AssertionError(f"{name}: unexpected exit {proc.returncode}, {proc.stderr!r}")
    return results


class Corpus(unittest.TestCase):
    def test_all_files(self):
        self.assertEqual({k for k, v in scan().items() if v == "decoded"}, GOLDEN)

    def test_all_physical_files(self):
        decoded = {k for k, v in scan(True).items() if v == "decoded"}
        self.assertEqual(decoded, PHYSICAL | STRUCTURAL)
        self.assertFalse(PHYSICAL & STRUCTURAL)
