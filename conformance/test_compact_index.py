"""Compact INT64 writers with exact bounds, dictionaries and split-block filters."""
from pathlib import Path
import tempfile
import unittest

import duckdb
import pyarrow.parquet as pq

from conformance.idl import exact, footer, spec
from conformance.test_flat import batch_transport, layout, transport
from conformance.test_list import transport as list_transport
from conformance.test_matrix import PQR, RS, run
from conformance.test_page_index import modify, region
from conformance.test_scan import scan


class CompactIndex(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src, self.dst, self.back = [Path(tmp.name)/x for x in ("raw", "file", "back")]

    def test_flat_index_interop(self):
        flags = [False, True, True]
        columns = [list(range(31)), [None]*4 + [10, 11, 12, None, 7, 9, 3, 2, -1]*3,
                   [-2**63, None, 2**63-1, 2]*7 + [None, None, -5]]
        self.src.write_bytes(batch_transport(columns, flags))
        for enc in ("plain", "dict", "delta", "split"):
            for codec in ("none", "snappy"):
                for writer in (PQR, RS):
                    with self.subTest(encoding=enc, codec=codec, writer=writer):
                        args = (13, 4, enc, codec)
                        run(writer, "flat-reuse-batch-v2-indexed-write", self.src, self.dst, "2", *map(str, args))
                        layout(self.dst.read_bytes(), 31, flags, *args, v2_columns=columns, indexed=True,
                               full_histograms=writer == PQR)
                        self.assertEqual(pq.read_table(self.dst).to_pydict(),
                                         {f"c{i}": col for i, col in enumerate(columns)})
                        for reader in (PQR, RS):
                            run(reader, "flat-reuse-batch-read", self.dst, self.back, "2")
                            self.assertEqual(self.src.read_bytes(), self.back.read_bytes())
                        self.assertEqual(scan(self.dst, 0, 13, 13), (1, 9, [(13, 13)]))
                        for i in (1, 2):
                            self.assertEqual(scan(self.dst, i, -1, 9)[2],
                                             [(j, v) for j, v in enumerate(columns[i])
                                              if v is not None and -1 <= v <= 9])

    def test_flat_index_order(self):
        flags = [False, True, False, True]
        columns = [[1, 8, 3, 10, 3, 11], [9, 4, None, None, 8, 1],
                   [0, 7, 1, 6, 2, 4], [None]*6]
        self.src.write_bytes(batch_transport(columns, flags))
        args = (6, 2, "plain", "none")
        run(PQR, "flat-batch-v2-indexed-crc-write", self.src, self.dst, "1", *map(str, args))
        data = self.dst.read_bytes()
        group = footer(data).row_groups[0]
        self.assertEqual([exact(spec.ColumnIndex, region(data, c, "column_index")).boundary_order
                          for c in group.columns], [1, 2, 0, 0])
        self.assertEqual(group.total_compressed_size, sum(c.meta_data.total_compressed_size for c in group.columns))

        def check(file):
            layout(file, 6, flags, *args, v2_columns=columns, indexed=True, full_histograms=True, crc=True)
        check(data)
        for name, edit, msg in [
            ("offset_index", lambda x: setattr(x.page_locations[1], "first_row_index", 1), "locations"),
            ("column_index", lambda x: x.null_counts.__setitem__(0, 2), "null counts"),
            ("column_index", lambda x: setattr(x, "boundary_order", 2), "boundary order"),
            ("column_index", lambda x: setattr(x, "definition_level_histograms", None), "histogram"),
        ]:
            with self.assertRaisesRegex(ValueError, msg):
                check(modify(data, name, edit))
        bad = bytearray(data)
        bad[group.columns[0].meta_data.data_page_offset + 1] ^= 1
        # Seek directly to page three. The first page header isn't visited.
        self.dst.write_bytes(bad)
        self.assertEqual(scan(self.dst, 0, 11, 11), (1, 2, [(5, 11)]))
        with self.assertRaises(ValueError):
            scan(self.dst, 0, 1, 1)

    def test_compact_bloom_chunks(self):
        columns = [list(range(31)), [None]*13 + [7, -4, None, 7]*4 + [None, -11]]
        self.src.write_bytes(batch_transport(columns, [False, True]))
        args = (13, 4, "dict", "snappy")
        run(PQR, "flat-batch-v2-bloom-write", self.src, self.dst, "1", *map(str, args), "1024")
        data = self.dst.read_bytes()
        layout(data, 31, [False, True], *args, v2_columns=columns, indexed=True, full_histograms=True,
               crc=True, bloom_bytes=1024, prefix=lambda g, i: (0 if i == 1 and g == 0 else 2 if g == 2 else 4, None))
        run(RS, "bloom", self.dst)
        with duckdb.connect(config={"threads": 1}) as db:
            for value, pruned in [(7, [True, False, False]), (0, [True]*3), (-11, [True, True, False])]:
                result = db.execute("select * from parquet_bloom_probe(?, 'c1', ?::bigint) order by 2",
                                    [str(self.dst), value]).fetchall()
                self.assertEqual([row[2] for row in result], pruned)
        self.assertEqual(pq.read_table(self.dst, page_checksum_verification=True)[1].to_pylist(), columns[1])
        self.assertEqual(scan(self.dst, 1, -11, -11, bloom=2), (1, 1, [(30, -11)]))
        self.assertEqual(scan(self.dst, 1, 0, 0, bloom=3), (0, 0, []))
        self.assertEqual(scan(self.dst, 1, 7, 7, bloom=1)[2],
                         [(i, 7) for i, v in enumerate(columns[1]) if v == 7])
        # Equal dense values in the LIST writer must produce identical bytes,
        # regardless of list boundaries, nulls, encoding and page size.
        rows = [None, [], [None], [7, -4, None, 7]*3, [7], [None], [-4, None], [7, -11], []]
        self.src.write_bytes(list_transport(rows))
        run(PQR, "list-v2-bloom-write", self.src, self.dst, "1", "3", "2", "delta", "snappy", "1024")
        lists = self.dst.read_bytes()
        self.assertEqual(pq.read_table(self.dst, page_checksum_verification=True)[0].to_pylist(), rows)
        self.assertEqual(scan(self.dst, 0, -11, -11, bloom=2)[2], [(7, -11)])
        for a, b in zip(footer(data).row_groups, footer(lists).row_groups, strict=True):
            self.assertEqual(region(data, a.columns[1].meta_data, "bloom_filter"),
                             region(lists, b.columns[0].meta_data, "bloom_filter"))

    def test_compact_bloom_fallback(self):
        for repeated in (False, True):
            values = list(range(65536)) + [65536, 0]
            if repeated:
                self.src.write_bytes(list_transport([values[:-2], values[-2:]]))
                args = ("list-v2-bloom-write", 2, 1)
            else:
                self.src.write_bytes(transport(values, False))
                args = ("flat-v2-bloom-write", len(values), 32768)
            cmd, group, page = args
            run(PQR, cmd, self.src, self.dst, "1", str(group), str(page), "dict", "none", "131072")
            col = footer(self.dst.read_bytes()).row_groups[0].columns[0].meta_data
            self.assertEqual([(x.encoding, x.count) for x in col.encoding_stats],
                             [(0, 1), (8, 1 if repeated else 2), (0, 1)])
            self.assertEqual(scan(self.dst, 0, 65536, 65536, bloom=0)[2],
                             [(1 if repeated else 65536, 65536)])
