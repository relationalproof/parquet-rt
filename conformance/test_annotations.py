"""Schema validation and preservation, without logical value conversion."""
from decimal import Decimal
from pathlib import Path
import subprocess
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import footer, replace_footer, spec
from conformance.test_matrix import run
from conformance.test_pages import PQR, CORPUS
from conformance.test_physical import rewrite


class Annotations(unittest.TestCase):
    def test_schema_annotations(self):
        examples = [
            (pa.string(), "臺北"), (pa.date32(), -7), (pa.time32("ms"), 345),
            (pa.time64("us"), 123456), (pa.time64("ns"), 123456789),
            (pa.timestamp("ms", tz="UTC"), -42), (pa.timestamp("us", tz="UTC"), 999),
            (pa.timestamp("ns"), -77), (pa.int8(), -128), (pa.int16(), -32768),
            (pa.uint8(), 255), (pa.uint16(), 65535), (pa.uint32(), 2**32 - 1),
            (pa.uint64(), 2**64 - 1), (pa.float16(), 0.5), (pa.json_(), '{"v":1}'),
            (pa.uuid(), bytes(range(16))), (pa.null(), None),
            (pa.decimal128(19, 5), Decimal("-1234567890.00005")),
            (pa.decimal128(9, 3), Decimal("456.789")),
        ]
        fields = [pa.field(f"f{i}", t, metadata={b"PARQUET:field_id": str(300 + i).encode()})
                  for i, (t, _) in enumerate(examples)]
        table = pa.Table.from_arrays([pa.array([v, None], t) for t, v in examples], schema=pa.schema(fields))
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            pq.write_table(table, src, store_decimal_as_integer=True, store_schema=False)
            result = rewrite(src, dst)
            self.assertTrue(result.equals(table))
            schema = footer(src.read_bytes()).schema
            self.assertEqual(footer(dst.read_bytes()).schema, schema)
            for offset, unit in enumerate(("MILLIS", "MICROS", "NANOS")):
                time = schema[3 + offset].logicalType.TIME
                stamp = schema[6 + offset].logicalType.TIMESTAMP
                self.assertIsNotNone(getattr(time.unit, unit))
                self.assertIsNotNone(getattr(stamp.unit, unit))
                self.assertFalse(time.isAdjustedToUTC)
                self.assertEqual(stamp.isAdjustedToUTC, offset < 2)
            for index, bits, signed in ((9, 8, True), (12, 16, False), (14, 64, False)):
                integer = schema[index].logicalType.INTEGER
                self.assertEqual((integer.bitWidth, integer.isSigned), (bits, signed))
            field = schema[-2]
            self.assertEqual((field.precision, field.scale, field.type_length), (19, 5, 9))
            self.assertEqual((field.logicalType.DECIMAL.precision, field.logicalType.DECIMAL.scale), (19, 5))
            original, written = pq.ParquetFile(src).schema, pq.ParquetFile(dst).schema
            self.assertTrue(original.equals(written))
            for i, field in enumerate(result.schema):
                self.assertEqual(field.metadata[b"PARQUET:field_id"], str(300 + i).encode())
            self.assertTrue({"STRING", "INT", "DECIMAL", "TIMESTAMP", "TIME", "DATE", "UUID",
                             "FLOAT16", "JSON", "UNKNOWN"}.issubset(
                                 {written.column(i).logical_type.type for i in range(len(fields))}))
            self.assertTrue({"UTF8", "DATE", "DECIMAL", "TIMESTAMP_MILLIS", "TIMESTAMP_MICROS",
                             "INT_8", "INT_16", "UINT_8", "UINT_16", "UINT_32", "UINT_64", "JSON"}.issubset(
                                 {written.column(i).converted_type for i in range(len(fields))}))

    def test_invalid_logical_type(self):
        with tempfile.TemporaryDirectory() as d:
            src = CORPUS / "data/int32_with_uuid_logical_type.parquet"
            dst = Path(d) / "out"
            result = subprocess.run([PQR, "physical", src, dst], capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 1)
            self.assertIn(b"logical type incompatible", result.stderr)
            self.assertFalse(dst.exists())

    def test_legacy_labels(self):
        import struct
        from conformance.test_wire import ONE
        # Single V1 PLAIN value and independently encoded Compact Protocol
        # schema annotations. Legacy INT_32 and INT_64 are normally omitted.
        cases = [
            (1, 7, struct.pack("<i", 1), "TIME_MILLIS"),
            (2, 8, struct.pack("<q", 2), "TIME_MICROS"),
            (1, 17, struct.pack("<i", -123), "INT_32"),
            (2, 18, struct.pack("<q", -234), "INT_64"),
            (6, 4, b"\x03\0\0\0red", "ENUM"),
            (7, 21, struct.pack("<III", 1, 2, 3), "INTERVAL"),
        ]
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            for typ, label, word, name in cases:
                with self.subTest(label=name):
                    data = bytearray(ONE)
                    data[7] = data[9] = len(word) * 2
                    data[45] = data[63] = typ * 2
                    data[78] = data[80] = data[86] = (17 + len(word)) * 2
                    data[52:52] = bytes([0x25, label * 2])
                    if name == "ENUM":
                        # LogicalType field 10 after ConvertedType field 6.
                        data[54:54] = bytes([0x4c, 0x4c, 0, 0])
                    if typ == 7:
                        data[46:47] = bytes([0x15, 24, 0x15])
                    data[-8:-4] = struct.pack("<I", len(data) - 29 - 8)
                    data[21:29] = word
                    src.write_bytes(data)
                    table = rewrite(src, dst)
                    self.assertTrue(table.equals(pq.read_table(src)))
                    self.assertEqual(dst.read_bytes(), src.read_bytes())

    def test_legacy_groups(self):
        # Impala uses ConvertedType without LogicalType. Check the Compact
        # Protocol fields (num_children, converted_type) after each name.
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "out"
            for name in ("nullable", "nonnullable"):
                src = CORPUS / f"data/{name}.impala.parquet"
                self.assertTrue(rewrite(src, dst).equals(pq.read_table(src)))
                for path in (src, dst):
                    data = path.read_bytes()
                    footer = data[-8-int.from_bytes(data[-8:-4], "little"):-8]
                    for group, children, converted in (
                        (b"int_array", 1, 3), (b"int_map", 1, 1), (b"map", 2, 2),
                    ):
                        fields = bytes([0x15, children * 2, 0x15, converted * 2, 0])
                        self.assertIn(group + fields, footer.lower())

    def test_file_groups(self):
        from conformance.test_physical import FILE_GROUPS

        def as_struct(path, count):
            # PyArrow rejects logical union arm 19. Remove just the empty FILE
            # annotation in a copy of the footer, leaving every page unchanged.
            data = path.read_bytes()
            start = len(data) - 8 - int.from_bytes(data[-8:-4], "little")
            footer = data[start:-8]
            tag = bytes.fromhex("5c 0c 26 00 00")
            self.assertEqual(footer.count(tag), count)
            footer = footer.replace(tag, b"")
            plain = data[:start] + footer + len(footer).to_bytes(4, "little") + b"PAR1"
            return pq.read_table(pa.BufferReader(plain))

        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "out"
            for name in sorted(FILE_GROUPS):
                src = CORPUS / name
                groups = 6 if "shapes" in name else 1
                subprocess.run([PQR, "physical", src, dst], timeout=5, check=True)
                result = as_struct(dst, groups)
                self.assertTrue(result.equals(as_struct(src, groups)))
                if groups == 1:
                    rows = result["file"].to_pylist()
                    self.assertEqual(rows[1]["inline"], b"")
                    self.assertEqual(rows[4]["offset"], 4096)
                    self.assertEqual(rows[6]["inline"], b"hello")
                    self.assertIsNone(rows[13])
                else:
                    self.assertEqual(result["attachments"][0].as_py()[0]["inline"], b"hello")
                    self.assertEqual(result["renditions"][0].as_py()[0][1]["size"], 100)

    def test_invalid_file_groups(self):
        original = (CORPUS / "data/file_reference.parquet").read_bytes()
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            for old, new, error in (
                (b"uri", b"URI", b"invalid FILE child"),
                (b"\x02\x18\x03uri", b"\x00\x18\x03uri", b"expected optional FILE leaf"),
                (b"\x04\x25\x02\x18\x04size", b"\x02\x25\x02\x18\x04size", b"invalid FILE child"),
                (b"\x06offset", b"\x04size", b"duplicate FILE child"),
            ):
                with self.subTest(old=old):
                    start = len(original) - 8 - int.from_bytes(original[-8:-4], "little")
                    footer = original[start:-8].replace(old, new, 1)
                    src.write_bytes(original[:start] + footer + len(footer).to_bytes(4, "little") + b"PAR1")
                    proc = subprocess.run([PQR, "physical", src, dst], capture_output=True, timeout=5)
                    self.assertEqual(proc.returncode, 1)
                    self.assertIn(error, proc.stderr)
                    self.assertFalse(dst.exists())

    def test_finite_vector_fallback(self):
        import re
        from conformance.test_physical import VECTORS

        def as_lists(path):
            # The pinned schema predates FINITE_VECTOR. Check preservation
            # of every dimension, then expose ConvertedType.LIST to PyArrow.
            data = path.read_bytes()
            start = len(data) - 8 - int.from_bytes(data[-8:-4], "little")
            footer = data[start:-8]
            tag = re.compile(rb"\x4c\x0c\x28\x15(.)\x00\x00", re.DOTALL)
            dimensions = [v[0] for v in tag.findall(footer)]
            self.assertEqual(dimensions, [2 * n for n in (5, 3, 2, 2, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2)])
            footer = tag.sub(b"", footer)
            plain = data[:start] + footer + len(footer).to_bytes(4, "little") + b"PAR1"
            return pq.read_table(pa.BufferReader(plain))

        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "out"
            for name in sorted(VECTORS):
                src = CORPUS / name
                subprocess.run([PQR, "physical", src, dst], timeout=5, check=True)
                result = as_lists(dst)
                self.assertEqual(result.shape, (6, 14))
                self.assertTrue(result.equals(as_lists(src)))
                self.assertEqual(result["vector_list"].to_pylist(), [
                    [], [None], [[1, 2]], [[3, 4], [5, 6]], [None, [7, 8]], [[9, 10], None, [11, 12]],
                ])
                for i in range(6):
                    self.assertEqual(result["vector_float"][i].as_py(), [i + 0.5, -0.0, 2**-149, -0.25, 100.0])

    def test_extended_annotations(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "input", Path(d) / "out"
            variant = CORPUS / "shredded_variant/case-001.parquet"
            run(PQR, "physical", variant, dst)
            schema = footer(variant.read_bytes()).schema
            self.assertEqual(schema[2].logicalType.VARIANT.specification_version, 1)
            self.assertEqual(footer(dst.read_bytes()).schema, schema)
            pq.write_table(pa.table({"shape": [b""], "region": [b""]}), src, store_schema=False)
            data = src.read_bytes()
            meta = footer(data)
            meta.schema[1].logicalType = spec.LogicalType(GEOMETRY=spec.GeometryType(crs="OGC:CRS84"))
            for name, code in spec.EdgeInterpolationAlgorithm._NAMES_TO_VALUES.items():
                with self.subTest(algorithm=name):
                    geo = spec.GeographyType(crs="EPSG:4326", algorithm=code)
                    meta.schema[2].logicalType = spec.LogicalType(GEOGRAPHY=geo)
                    src.write_bytes(replace_footer(data, meta))
                    run(PQR, "physical", src, dst)
                    self.assertEqual(footer(dst.read_bytes()).schema, meta.schema)
