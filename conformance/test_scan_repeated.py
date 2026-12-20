"""Row identities and position counts for repeated leaf predicates."""
from pathlib import Path
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import exact, footer, parse, replace_footer, spec
from conformance.test_list import transport
from conformance.test_matrix import PQR, run
from conformance.test_page_index import modify, region
from conformance.test_scan import scan


class RepeatedScan(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src, self.dst = (Path(tmp.name)/name for name in ("input", "rewritten"))

    def nested(self, version="2.0", indexed=True, dictionary=True):
        rows = [None, [], [None, [None, None, None]], [[-9, -8]],
                [[1, 2], None, [], [2, None]], [[1], [3, 4]], [[9, 12]], [[8]]]
        table = pa.table({"v": pa.array(rows*2, pa.list_(pa.list_(pa.int64())))})
        pq.write_table(table, self.src, row_group_size=8, max_rows_per_page=2, write_batch_size=2,
                       use_dictionary=dictionary, write_page_index=indexed, data_page_version=version,
                       write_page_checksum=True, compression="snappy")
        return pq.read_table(self.src, page_checksum_verification=True)[0].to_pylist()

    def test_nested_list_scan(self):
        for version, indexed, dictionary in (("1.0", True, True), ("2.0", True, False),
                                             ("1.0", False, False), ("2.0", False, True)):
            rows = self.nested(version, indexed, dictionary)
            run(PQR, "physical-indexed", self.src, self.dst, "delta", "snappy", "2")
            for path in (self.src, self.dst):
                for lo, hi, n in [(-10, -8, 2), (1, 2, 2), (0, 0, 0), (-99, 99, 6)]:
                    with self.subTest(version=version, indexed=indexed, path=path, lo=lo):
                        expected = [(i, x) for i, outer in enumerate(rows) for inner in outer or []
                                    for x in inner or [] if x is not None and lo <= x <= hi]
                        decoded, skipped, hits = scan(path, 0, lo, hi)
                        self.assertEqual(hits, expected)
                        if indexed or path == self.dst:
                            self.assertEqual((decoded, skipped), (n, 8-n))
                        else:
                            self.assertEqual(skipped, 0)

    def test_scan_level_histograms(self):
        self.nested()
        data = self.src.read_bytes()
        col = footer(data).row_groups[0].columns[0]
        index = exact(spec.ColumnIndex, region(data, col, "column_index"))
        self.assertEqual(index.null_counts, [2, 4, 3, 0])
        self.assertEqual(index.repetition_level_histograms[6:9], [2, 4, 3])
        for reps, defs in ((True, False), (False, True), (False, False)):
            def drop(x):
                if not reps:
                    x.repetition_level_histograms = None
                if not defs:
                    x.definition_level_histograms = None
            self.dst.write_bytes(modify(data, "column_index", drop))
            self.assertEqual(scan(self.dst, 0, 2, 2), (2, 6, [(4, 2), (4, 2), (12, 2), (12, 2)]))
        for edit, error in [
            (lambda x: x.repetition_level_histograms.__setitem__(6, 1), "wrong repetition row count"),
            (lambda x: x.definition_level_histograms.__setitem__(17, 5), "definition histogram"),
            (lambda x: x.null_counts.__setitem__(2, 2), "definition histogram"),
            (lambda x: x.repetition_level_histograms.__setitem__(slice(7, 9), [2**63-1]*2),
             "histogram overflow"),
        ]:
            self.dst.write_bytes(modify(data, "column_index", edit))
            with self.assertRaisesRegex(ValueError, error):
                scan(self.dst, 0, 1, 2)

    def test_packed_list_masks(self):
        # Pair every possible eight-position repetition mask with every
        # presence mask. All positions represent elements, including nulls.
        rows, expected = [], []
        for rep in range(256):
            for present in range(256):
                for bit in range(8):
                    if not (rep >> bit) & 1:
                        rows.append([])
                    value = None
                    if (present >> bit) & 1:
                        value = (rep*256 + present)*8 + bit
                        expected.append((len(rows)-1, value))
                    rows[-1].append(value)
        self.src.write_bytes(transport(rows))
        n = str(len(rows))
        run(PQR, "list-v2-write", self.src, self.dst, "1", n, n, "delta", "none")
        data = self.dst.read_bytes()
        header, size = parse(spec.PageHeader, data[4:260])
        page = header.data_page_header_v2
        start = 4 + size
        # The writer used one packed run for each stream (65,536 groups).
        for pos in (start, start + page.repetition_levels_byte_length):
            self.assertEqual(data[pos:pos+3], bytes([129, 128, 8]))
        self.assertEqual(scan(self.dst, 0, 0, 2**19-1), (1, 0, expected))

    def test_packed_list_positions(self):
        # Sixteen positions. Row four crosses the boundary between two
        # packed groups, and row five begins with a null element.
        rows = [None, [], [None], [10, None, 11], [12, 13, 14], [None, 15], [], [16, 17], None, [18]]
        table = pa.table({"v": rows})
        pq.write_table(table, self.src, use_dictionary=False, compression=None,
                       data_page_version="2.0", write_statistics=False)
        data = self.src.read_bytes()
        offset = footer(data).row_groups[0].columns[0].meta_data.data_page_offset
        header, size = parse(spec.PageHeader, data[offset:])
        start = offset + size
        self.assertEqual(header.data_page_header_v2.num_values, 16)
        self.assertEqual(data[start:start+4], bytes([5, 176, 37, 5]))
        for low, high in ((10, 18), (13, 15), (18, 18), (0, 2)):
            expected = [(i, x) for i, row in enumerate(rows) for x in row or []
                        if x is not None and low <= x <= high]
            self.assertEqual(scan(self.src, 0, low, high), (1, 0, expected))
        for pos, mask, error in (
                (0, 2, "packed LIST run"),       # three groups exceed sixteen positions
                (1, 1, "invalid LIST levels"),   # page starts with a continuation
                (1, 4, "invalid LIST levels"),   # continuation after an empty list
                (2, 1, "wrong LIST V2 counts"),  # remove continuation across a group
                (5, 128, "invalid LIST levels"),  # previous element becomes an empty list
                (7, 64, "wrong LIST V2 counts")):
            bad = bytearray(data)
            bad[start+pos] ^= mask
            self.dst.write_bytes(bad)
            with self.subTest(pos=pos, mask=mask), self.assertRaisesRegex(ValueError, error):
                scan(self.dst, 0, 10, 18)

    def test_scan_row_boundaries(self):
        for version in ("1.0", "2.0"):
            for indexed in (False, True):
                with self.subTest(version=version, indexed=indexed):
                    # Each page has two rows and three positions. Without statistics,
                    # an indexed input carries page offsets but no histograms.
                    table = pa.table({"v": [[4, 5], [], [6, 7], None]})
                    pq.write_table(table, self.src, use_dictionary=False, compression=None,
                                   data_page_version=version, max_rows_per_page=2, write_batch_size=2,
                                   write_page_index=indexed, write_statistics=False)
                    data = self.src.read_bytes()
                    meta = footer(data)
                    col = meta.row_groups[0].columns[0]
                    self.assertIsNone(col.column_index_offset)
                    self.assertEqual(col.offset_index_offset is not None, indexed)
                    self.assertEqual(scan(self.src, 0, 4, 7), (2, 0, [(0, 4), (0, 5), (2, 6), (2, 7)]))
                    offset = col.meta_data.data_page_offset
                    for page in range(2):
                        header, size = parse(spec.PageHeader, data[offset:])
                        start = offset + size
                        bit = start + (5 if version == "1.0" else 1)
                        self.assertEqual(data[bit-1:bit+1], b"\3\2")
                        # Neither the chunk start nor a page following an empty
                        # list can continue the preceding repeated group.
                        bad = bytearray(data)
                        bad[bit] |= 1
                        self.dst.write_bytes(bad)
                        with self.assertRaisesRegex(ValueError, "continuation|begins inside|invalid LIST levels"):
                            scan(self.dst, 0, 4, 7)
                        offset = start + header.compressed_page_size
                    for count in (3, 5, 7, 67108865):
                        col.meta_data.num_values = count
                        self.dst.write_bytes(replace_footer(data, meta))
                        with self.assertRaises(ValueError):
                            scan(self.dst, 0, 4, 7)
                    if indexed:
                        bad = modify(data, "offset_index",
                                     lambda x: setattr(x.page_locations[1], "first_row_index", 1))
                        self.dst.write_bytes(bad)
                        with self.assertRaisesRegex(ValueError, "page differs from index"):
                            scan(self.dst, 0, 4, 7)

    def test_scan_multiple_repeated_paths(self):
        # Map key and value leaves share the outer row but have different
        # levels. Only a present item inside the value list can match.
        top = 2**64-1
        rows = [None, [], [(1, []), (2, None)], [(3, [top, None, top-1]), (4, [top])],
                [(2, [1])], [(1, [top-2, top-3])]]
        typ = pa.map_(pa.int32(), pa.list_(pa.uint64()))
        table = pa.table({"m": pa.array(rows*2, typ)})
        for version in ("1.0", "2.0"):
            pq.write_table(table, self.src, row_group_size=6, max_rows_per_page=2, write_batch_size=2,
                           data_page_version=version, use_dictionary=True, write_page_index=True,
                           write_page_checksum=True, compression="snappy")
            actual = pq.read_table(self.src, page_checksum_verification=True)[0].to_pylist()
            keys = [(i, k) for i, row in enumerate(actual) for k, v in row or [] if k >= 2]
            items = [(i, v) for i, row in enumerate(actual) for k, vs in row or []
                     for v in vs or [] if v is not None and v >= top-1]
            run(PQR, "physical-indexed", self.src, self.dst, "dict", "snappy", "2")
            for path in (self.src, self.dst):
                with self.subTest(path=path, version=version):
                    self.assertEqual(scan(path, 0, 2, 4), (4, 2, keys))
                    self.assertEqual(scan(path, 1, top-1, top, kind="scan-unsigned"), (2, 4, items))
