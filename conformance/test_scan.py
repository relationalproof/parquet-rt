"""Selective signed-integer scan checks, including proof of page skipping."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import exact, footer, replace_footer, spec
from conformance.test_matrix import run
from conformance.test_page_index import modify, region
from conformance.test_pages import PQR


def scan(src, column, low, high, bloom=None):
    dst = src.parent / "rows"
    dst.unlink(missing_ok=True)
    result = subprocess.run([PQR, "scan", src, dst, str(column), str(low), str(high)],
                            capture_output=True, timeout=5)
    if result.returncode == 1 and not dst.exists():
        raise ValueError(result.stderr.decode().strip())
    result.check_returncode()
    data = dst.read_bytes()
    groups, decoded, skipped = struct.unpack_from("<QQQ", data)
    if bloom is not None and bloom != groups:
        raise AssertionError(f"expected {bloom} Bloom skips, got {groups}")
    return decoded, skipped, list(struct.iter_unpack("<Qq", data[24:]))


class Scan(unittest.TestCase):
    def test_selective_scan(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "input"
            table = pa.table({"a": pa.array(range(-512, 512), pa.int32()),
                              "b": [None if i % 5 == 0 or i < 200 else i // 3 for i in range(1024)],
                              "c": [2**63-1, -2**63, None, 7] * 256})
            for version, dictionary, indexed in (("1.0", True, True), ("2.0", False, True),
                                                  ("1.0", False, False), ("2.0", True, False)):
                pq.write_table(table, src, write_page_index=indexed, write_page_checksum=True,
                               use_dictionary=dictionary, data_page_version=version, compression="snappy",
                               row_group_size=353, data_page_size=32, write_batch_size=24)
                for col, low, high in ((0, -102, 1), (1, 213, 213), (2, -2**63, -2**63),
                                       (2, 7, 2**63-1), (1, -5, -1)):
                    with self.subTest(column=col, version=version, indexed=indexed):
                        decoded, skipped, matches = scan(src, col, low, high)
                        self.assertEqual(matches, [(i, v) for i, v in enumerate(table[col].to_pylist())
                                                   if v is not None and low <= v <= high])
                        if not indexed:
                            self.assertEqual(skipped, 0)
                        elif col < 2:
                            self.assertGreater(skipped, 0)
                            if high == -1:
                                self.assertEqual(decoded, 0)

    def test_skip_crc_only_for_pruned_pages(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "input", Path(d) / "output"
            pq.write_table(pa.table({"n": range(256)}), src)
            run(PQR, "snappy", src, dst, "256", "32")
            data = bytearray(dst.read_bytes())
            col = footer(data).row_groups[0].columns[0]
            offsets = exact(spec.OffsetIndex, region(data, col, "offset_index"))
            page = offsets.page_locations[0]
            data[page.offset + page.compressed_page_size - 1] ^= 1
            dst.write_bytes(data)
            self.assertEqual(scan(dst, 0, 101, 102), (1, 7, [(101, 101), (102, 102)]))
            with self.assertRaisesRegex(ValueError, "checksum"):
                scan(dst, 0, 0, 0)
            # Without a declared ordering even apparently valid bounds must
            # not eliminate data. The damaged page must now be visited.
            meta = footer(data)
            meta.column_orders = None
            dst.write_bytes(replace_footer(bytes(data), meta))
            with self.assertRaisesRegex(ValueError, "checksum"):
                scan(dst, 0, 101, 102)

    def test_scan_guardrails(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "input"
            pq.write_table(pa.table({"signed": [1, 2], "unsigned": pa.array([1, 2], pa.uint32()),
                                     "nested": [[1, 2], None]}), src, write_page_index=True)
            for col, lo, hi in ((0, 1, 0), (1, 1, 2), (2, 1, 2), (3, 1, 2)):
                with self.assertRaises(ValueError):
                    scan(src, col, lo, hi)
            data = src.read_bytes()
            for change, message in (
                    (lambda x: x.min_values.__setitem__(0, b"x"), "invalid INT64 bound"),
                    (lambda x: x.max_values.__setitem__(0, bytes(8)), "reversed page bounds"),
                    (lambda x: x.null_counts.__setitem__(0, 99), "inconsistent null page")):
                src.write_bytes(modify(data, "column_index", change))
                with self.assertRaisesRegex(ValueError, message):
                    scan(src, 0, 1, 2)

    def test_bloom_group_pruning(self):
        from conformance.idl import parse
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "input", Path(d) / "output"
            for typ in (pa.int32(), pa.int64()):
                values = [None, -5, 13, 13] * 256 + [7, None, 7, -11]
                pq.write_table(pa.table({"x": pa.array(values, typ)}), src)
                run(PQR, "with-bloom", src, dst)
                data = bytearray(dst.read_bytes())
                meta = footer(data)
                for g in meta.row_groups:
                    col = g.columns[0].meta_data
                    start = col.bloom_filter_offset
                    header, n = parse(spec.BloomFilterHeader, data[start:])
                    self.assertEqual(header.numBytes, 1024)
                    self.assertEqual(n + header.numBytes, col.bloom_filter_length)
                    self.assertIsNotNone(header.algorithm.BLOCK)
                    self.assertIsNotNone(header.hash.XXHASH)
                    self.assertIsNotNone(header.compression.UNCOMPRESSED)
                    data[start+n:start+n+header.numBytes] = b"\xff" * header.numBytes
                self.assertEqual(scan(dst, 0, 7, 7, bloom=1), (1, 0, [(1024, 7), (1026, 7)]))
                self.assertEqual(scan(dst, 0, 0, 0, bloom=2), (0, 0, []))
                self.assertEqual(scan(dst, 0, -11, -11, bloom=1)[2], [(1027, -11)])
                self.assertEqual(scan(dst, 0, 6, 8, bloom=0)[2], [(1024, 7), (1026, 7)])
                dst.write_bytes(data)
                self.assertEqual(scan(dst, 0, 0, 0, bloom=0), (5, 0, []))
