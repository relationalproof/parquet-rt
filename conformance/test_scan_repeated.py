"""Row identities and position counts for repeated leaf predicates."""
from pathlib import Path
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import exact, footer, replace_footer, spec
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
