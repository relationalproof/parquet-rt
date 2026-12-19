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

    def test_checksum(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        values = [-2**63, -7, 0, 1, 2**63 - 1]
        schema = pa.schema([pa.field("id", pa.int64(), nullable=False)])
        table = pa.Table.from_arrays([pa.array(values)], schema=schema)
        with tempfile.TemporaryDirectory() as folder:
            for version in ("1.0", "2.0"):
                path = Path(folder) / "checksum.parquet"
                pq.write_table(table, path, compression=None, use_dictionary=False,
                               write_page_checksum=True, data_page_version=version)
                raw = struct.pack("<5q", *values)
                self.assertEqual(decode(path), raw)
                data = bytearray(path.read_bytes())
                data[data.index(raw)] ^= 1
                path.write_bytes(data)
                with self.assertRaisesRegex(ValueError, "page checksum mismatch"):
                    decode(path)

    def test_apache_int32_checksums(self):
        import pyarrow.parquet as pq
        path = CORPUS / "data/datapage_v1-uncompressed-checksum.parquet"
        table = pq.read_table(path, page_checksum_verification=True)
        self.assertEqual(table.shape, (5120, 2))
        expected = b"".join(struct.pack("<5120q", *col.to_pylist()) for col in table.columns)
        self.assertEqual(decode(path), expected)
        with self.assertRaisesRegex(ValueError, "page checksum mismatch"):
            decode(CORPUS / "data/datapage_v1-corrupt-checksum.parquet")


def inspect(path):
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "fields"
        subprocess.run([PQR, "inspect", path, out], check=True, timeout=5)
        with out.open("rb") as f:
            def unpack(fmt):
                return struct.unpack(fmt, f.read(struct.calcsize(fmt)))
            result = []
            for _ in range(unpack("<I")[0]):
                name = f.read(unpack("<I")[0]).decode()
                width, optional, rows = unpack("<BBQ")
                values = []
                for _ in range(rows):
                    valid, value = unpack("<Bq")
                    values.append(value if valid else None)
                result.append((name, width, bool(optional), values))
            if f.read(1):
                raise ValueError("unexpected trailing inspect bytes")
            return result


class Nullable(unittest.TestCase):
    def test_null_page(self):
        import pyarrow.parquet as pq
        path = CORPUS / "data/int32_with_null_pages.parquet"
        values = pq.read_table(path).column(0).to_pylist()
        self.assertEqual(values.count(None), 275)
        self.assertEqual(values[200:300], [None] * 100)
        self.assertEqual(inspect(path), [("int32_field", 4, True, values)])
        with self.assertRaisesRegex(ValueError, "null value requires decode_table"):
            decode(path)

    def test_nullable_round_trips(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        import random
        rng = random.Random(20261219)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "levels.parquet"
            for version in ("1.0", "2.0"):
                for n in (1, 7, 8, 9, 63, 64, 65, 129, 1025):
                    with self.subTest(version=version, rows=n):
                        a = [rng.randrange(-2**31, 2**31) if rng.randrange(2) else None
                             for _ in range(n)]
                        b = [None] * (n // 2) + [0] * (n - n // 2)
                        t = pa.table({"細": pa.array(a, type=pa.int32()),
                                      "wide": pa.array(b, type=pa.int64())})
                        pq.write_table(t, path, row_group_size=65, use_dictionary=False,
                                       compression=None, data_page_version=version)
                        self.assertEqual(inspect(path), [("細", 4, True, a), ("wide", 8, True, b)])
