"""Field-level assertions against Apache's generated Thrift structures."""
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import spec, parse, footer, replace_footer
from conformance.test_encodings import expected
from conformance.test_matrix import run
from conformance.test_pages import PQR, decode, inspect


class Protocol(unittest.TestCase):
    def test_dense_wire_fields(self):
        with tempfile.TemporaryDirectory() as d:
            raw, out = Path(d) / "in", Path(d) / "out"
            raw.write_bytes(struct.pack("<14q", *range(-7, 7)))
            run(PQR, "write", raw, out, "1", "2", "5", "3")
            data = out.read_bytes()
            meta = footer(data)
            self.assertEqual(meta.num_rows, 7)
            self.assertEqual(len(meta.schema), 3)
            self.assertEqual((meta.schema[0].name, meta.schema[0].num_children), ("schema", 2))
            self.assertEqual(len(meta.row_groups), 2)
            pos = 4
            for group, rows in zip(meta.row_groups, [5, 2]):
                start = pos
                self.assertEqual(group.num_rows, rows)
                self.assertEqual(len(group.columns), 2)
                for i, chunk in enumerate(group.columns):
                    field = meta.schema[i + 1]
                    self.assertEqual((field.type, field.name, field.repetition_type),
                                     (spec.Type.INT64, f"c{i}", spec.FieldRepetitionType.REQUIRED))
                    self.assertEqual(chunk.file_offset, 0)
                    col = chunk.meta_data
                    self.assertEqual((col.type, col.path_in_schema, col.codec, col.num_values),
                                     (field.type, [field.name], spec.CompressionCodec.UNCOMPRESSED, rows))
                    self.assertEqual(col.encodings, [spec.Encoding.PLAIN, spec.Encoding.RLE])
                    self.assertEqual(col.data_page_offset, pos)
                    for first in range(0, rows, 3):
                        page, size = parse(spec.PageHeader, data[pos:])
                        n = min(3, rows - first)
                        self.assertEqual(page.type, spec.PageType.DATA_PAGE)
                        self.assertEqual((page.compressed_page_size, page.uncompressed_page_size),
                                         (8 * n, 8 * n))
                        h = page.data_page_header
                        self.assertEqual((h.num_values, h.encoding, h.definition_level_encoding,
                                          h.repetition_level_encoding), (n, 0, 3, 3))
                        pos += size + 8 * n
                    self.assertEqual(col.total_compressed_size, pos - col.data_page_offset)
                    self.assertEqual(col.total_uncompressed_size, col.total_compressed_size)
                self.assertEqual(group.total_byte_size, pos - start)
            self.assertEqual(pos, len(data) - 8 - int.from_bytes(data[-8:-4], "little"))
            # Serialize with Apache field IDs independently of the Rattle writer.
            meta.schema[1].name = "改名"
            for group in meta.row_groups:
                group.columns[0].meta_data.path_in_schema = ["改名"]
            out.write_bytes(replace_footer(data, meta))
            self.assertEqual(inspect(out)[0][0], "改名")
            self.assertEqual(decode(out), raw.read_bytes())

    def test_v2_wire_fields(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "in", Path(d) / "out"
            table = pa.table({"n": pa.array(([None, -9, None, 2] * 100) + [1], pa.int32())})
            pq.write_table(table, src)
            for command, compressed in (("rewrite", False), ("snappy", True)):
                run(PQR, command, src, out)
                data = out.read_bytes()
                page, size = parse(spec.PageHeader, data[4:])
                h = page.data_page_header_v2
                n = 256 if compressed else 63
                self.assertEqual(page.type, spec.PageType.DATA_PAGE_V2)
                self.assertEqual((h.num_rows, h.num_values, h.num_nulls, h.encoding),
                                 (n, n, (n + 1) // 2, spec.Encoding.PLAIN))
                self.assertEqual(h.repetition_levels_byte_length, 0)
                self.assertEqual(h.definition_levels_byte_length, 1 + (n + 7) // 8)
                self.assertEqual(h.is_compressed, compressed)
                self.assertEqual(page.uncompressed_page_size, h.definition_levels_byte_length + n // 2 * 4)
                body = data[4+size:4+size+page.compressed_page_size]
                self.assertEqual(zlib.crc32(body), page.crc & 0xffffffff)
                self.assertEqual(inspect(out), expected(table))
                self.assertTrue(pq.read_table(out, page_checksum_verification=True).equals(table))

    def test_dictionary_wire_fields(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "in", Path(d) / "out"
            table = pa.table({"x": [9, 9, None, 11, -10] * 20})
            pq.write_table(table, src, use_dictionary=True)
            run(PQR, "physical-dict", src, out)
            for path in (src, out):
                data = path.read_bytes()
                col = footer(data).row_groups[0].columns[0].meta_data
                self.assertEqual(col.dictionary_page_offset, 4)
                header, size = parse(spec.PageHeader, data[4:])
                self.assertEqual(header.type, spec.PageType.DICTIONARY_PAGE)
                h = header.dictionary_page_header
                self.assertEqual((h.num_values, h.encoding), (3, spec.Encoding.PLAIN))
                self.assertEqual(col.data_page_offset, 4 + size + header.compressed_page_size)
                self.assertEqual(inspect(path), expected(table))
                self.assertTrue(pq.read_table(path).equals(table))

    def test_page_headers(self):
        from conformance.test_page_index import word
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "in", Path(d) / "out"
            table = pa.table({"n": [-7, None, 0, 7] * 256, "s": ["z", "", None, "p"] * 256})
            for version in ("1.0", "2.0"):
                pq.write_table(table, src, write_page_checksum=True, data_page_version=version,
                               row_group_size=610, write_batch_size=32, data_page_size=24)
                data = src.read_bytes()
                expected_bytes = bytearray()
                for group in footer(data).row_groups:
                    for chunk in group.columns:
                        col = chunk.meta_data
                        pos = col.dictionary_page_offset
                        end = pos + col.total_compressed_size
                        records = []
                        while pos < end:
                            h, length = parse(spec.PageHeader, data[pos:])
                            record = bytearray(struct.pack("<6Q", pos, h.type, length, h.compressed_page_size,
                                                           h.uncompressed_page_size, h.crc & 0xffffffff))
                            dictionary = h.dictionary_page_header
                            sorted_flag = dictionary.is_sorted if dictionary else None
                            record.append(2 if sorted_flag is None else int(sorted_flag))
                            record.append(dictionary is None)
                            if not dictionary:
                                page = h.data_page_header or h.data_page_header_v2
                                stats = page.statistics
                                record.extend(word(stats.null_count))
                                for bound in (stats.min_value, stats.max_value):
                                    record.extend(word(len(bound)) + bound)
                            records.append(record)
                            pos += length + h.compressed_page_size
                        self.assertEqual(pos, end)
                        self.assertGreater(len(records), 2)
                        expected_bytes.extend(word(len(records)) + b"".join(records))
                run(PQR, "headers", src, out)
                self.assertEqual(out.read_bytes(), expected_bytes)

    def test_dictionary_order(self):
        with tempfile.TemporaryDirectory() as d:
            src, out, report = [Path(d) / name for name in ("in", "out", "headers")]
            for typ in (pa.int32(), pa.int64(), pa.uint32()):
                for values in ([3, None, 1, 2], [1, 256, 1], [-1, 0, 1]):
                    if pa.types.is_unsigned_integer(typ) and min(v for v in values if v is not None) < 0:
                        continue
                    table = pa.table({"n": pa.array(values, typ)})
                    pq.write_table(table, src)
                    run(PQR, "physical-dict", src, out)
                    page, _ = parse(spec.PageHeader, out.read_bytes()[4:])
                    flag = None if pa.types.is_unsigned_integer(typ) else values[0] == 3
                    self.assertIs(page.dictionary_page_header.is_sorted, flag)
                    run(PQR, "headers", out, report)
                    self.assertEqual(report.read_bytes()[56], 2 if flag is None else int(flag))
                    self.assertTrue(pq.read_table(out).equals(table))
