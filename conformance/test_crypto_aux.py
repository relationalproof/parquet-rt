"""Cross-reader checks of authenticated page indexes and split-block filters."""
from pathlib import Path
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import exact, footer, parse, replace_footer, spec
from conformance.test_crypto import DATA, crypto, keys
from conformance.test_flat import batch_transport
from conformance.test_matrix import java, PQR, run
from conformance.test_page_index import modify, region
from conformance.test_scan import scan


class CryptoAux(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.plain, self.back, self.meta = (self.root/name for name in ("plain", "back", "footer"))

    def indexed(self):
        src = self.root/"src"
        table = pa.table({"a": list(range(2048)), "b": [5]*1024 + [19]*1024})
        pq.write_table(table, src, compression=None)
        run(PQR, "with-bloom", src, self.plain)
        return table

    def check_positions(self, path):
        data = path.read_bytes()
        for group in footer(data).row_groups:
            for col in group.columns:
                loc = exact(spec.OffsetIndex, region(data, col, "offset_index"))
                self.assertEqual(loc.page_locations[0].offset, col.meta_data.data_page_offset)
                for p in loc.page_locations:
                    h, n = parse(spec.PageHeader, data[p.offset:])
                    self.assertEqual(p.compressed_page_size, n+h.compressed_page_size)

    def test_encrypted_aux(self):
        table = self.indexed()
        pairs = []
        for command in ("encrypt", "encrypt-split", "encrypt-signed"):
            for mode in ("gcm", "ctr"):
                dst = self.root/f"{command}_{mode}_aad.parquet"
                with self.subTest(command=command, mode=mode):
                    crypto(command, self.plain, dst, keys(dst), mode, "tester")
                    crypto("decrypt-file", dst, self.back, keys(dst), mode, "tester")
                    self.assertTrue(pq.read_table(self.back, page_checksum_verification=True).equals(table))
                    self.check_positions(self.back)
                    self.assertEqual(scan(self.back, 0, 1200, 1200, bloom=1), (1, 3, [(1200, 1200)]))
                    self.assertEqual(scan(self.back, 1, 5, 5, bloom=1), (4, 0, [(i, 5) for i in range(1024)]))
                    pairs.extend([dst, self.plain])
        java("crypto-aux", *pairs)

    def test_apache_encrypted_aux(self):
        src = DATA/"encrypt_columns_and_footer_bloom_filter.parquet.encrypted"
        crypto("decrypt-file", src, self.back, keys(src))
        self.check_positions(self.back)
        cols = footer(self.back.read_bytes()).row_groups[0].columns
        self.assertEqual([c.meta_data.bloom_filter_length for c in cols], [2064, 2064, None, None])
        java("crypto-aux", src, self.back)

    def test_legacy_bloom_length(self):
        self.indexed()
        data = self.plain.read_bytes()
        meta = footer(data)
        for group in meta.row_groups:
            for col in group.columns:
                col.meta_data.bloom_filter_length = None
        legacy = self.root/"legacy"
        legacy.write_bytes(replace_footer(data, meta))
        dst = self.root/"encrypted"
        crypto("encrypt", legacy, dst, keys(dst))
        crypto("decrypt-file", dst, self.back, keys(dst))
        restored = self.back.read_bytes()
        for orig, new in zip(footer(data).row_groups, footer(restored).row_groups, strict=True):
            for a, b in zip(orig.columns, new.columns, strict=True):
                self.assertEqual(region(data, a.meta_data, "bloom_filter"),
                                 region(restored, b.meta_data, "bloom_filter"))

    def test_encrypted_compact_filters(self):
        columns = [list(range(48)), [None]*16 + [-5, 7, None, 7]*4 + [-9, 11]*8]
        src = self.root/"src"
        src.write_bytes(batch_transport(columns, [False, True]))
        run(PQR, "flat-batch-v2-bloom-write", src, self.plain, "1", "16", "4", "dict", "snappy", "1024")
        original = self.plain.read_bytes()
        for mode in ("gcm", "ctr"):
            sealed = self.root/f"private_{mode}"
            crypto("encrypt-split", self.plain, sealed, keys(sealed), mode)
            crypto("decrypt-file", sealed, self.back, keys(sealed), mode)
            self.check_positions(self.back)
            restored = self.back.read_bytes()
            for a, b in zip(footer(original).row_groups, footer(restored).row_groups, strict=True):
                for x, y in zip(a.columns, b.columns, strict=True):
                    self.assertEqual(region(original, x, "column_index"), region(restored, y, "column_index"))
                    self.assertEqual(region(original, x.meta_data, "bloom_filter"),
                                     region(restored, y.meta_data, "bloom_filter"))
            self.assertEqual(pq.read_table(self.back, page_checksum_verification=True)[1].to_pylist(), columns[1])
            self.assertEqual(scan(self.back, 1, 7, 7, bloom=2),
                             (4, 0, [(i, 7) for i, x in enumerate(columns[1]) if x == 7]))

    def test_encrypted_offset_only(self):
        table = pa.table({"a": list(range(80)), "b": [None, 7]*40})
        pq.write_table(table, self.plain, write_statistics=False, write_page_index=True,
                       max_rows_per_page=10, write_batch_size=10, row_group_size=40)
        dst = self.root/"encrypted"
        for command in ("encrypt", "encrypt-split", "encrypt-signed"):
            with self.subTest(command=command):
                crypto(command, self.plain, dst, keys(dst))
                crypto("decrypt-file", dst, self.back, keys(dst))
                self.check_positions(self.back)
                self.assertTrue(pq.read_table(self.back).equals(table))
                for group in footer(self.back.read_bytes()).row_groups:
                    for col in group.columns:
                        self.assertIsNone(col.column_index_offset)
                self.assertEqual(scan(self.back, 0, 79, 79), (8, 0, [(79, 79)]))

    def test_reject_damaged_aux(self):
        self.indexed()
        dst = self.root/"encrypted"
        bad = self.root/"damaged"
        for mode in ("gcm", "ctr"):
            crypto("encrypt", self.plain, dst, keys(dst), mode)
            crypto("crypto-footer", dst, self.meta, keys(dst), mode)
            c = exact(spec.FileMetaData, self.meta.read_bytes()).row_groups[0].columns[0]
            sealed = dst.read_bytes()
            header = c.meta_data.bloom_filter_offset
            bits = header + 4 + int.from_bytes(sealed[header:header+4], "little")
            for pos in (header, bits, c.offset_index_offset, c.column_index_offset):
                with self.subTest(mode=mode, pos=pos):
                    data = bytearray(sealed)
                    data[pos+4] ^= 1
                    bad.write_bytes(data)
                    with self.assertRaisesRegex(ValueError, "rejected module"):
                        crypto("decrypt-file", bad, self.back, keys(dst), mode)
        plain = self.plain.read_bytes()
        bad.write_bytes(modify(plain, "offset_index", lambda idx: setattr(idx.page_locations[0],
                                                                          "compressed_page_size", 1)))
        with self.assertRaisesRegex(ValueError, "mismatched crypto page location"):
            crypto("encrypt", bad, self.back, keys(dst))
        meta = footer(plain)
        meta.row_groups[0].columns[0].meta_data.bloom_filter_length += 1
        bad.write_bytes(replace_footer(plain, meta))
        with self.assertRaisesRegex(ValueError, "wrong Bloom filter length"):
            crypto("encrypt", bad, self.back, keys(dst))
        meta = footer(plain)
        col = meta.row_groups[0].columns[0]
        col.offset_index_offset = col.offset_index_length = None
        bad.write_bytes(replace_footer(plain, meta))
        with self.assertRaisesRegex(ValueError, "column index without offset index"):
            crypto("encrypt", bad, self.back, keys(dst))
