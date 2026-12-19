"""Physical read and rewrite checks. Logical annotations are passed through."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.test_pages import PQR, CORPUS

SHREDDED = {f"shredded_variant/{p.name}" for p in (CORPUS / "shredded_variant").glob("case-*.parquet")}
GEO = {p.relative_to(CORPUS).as_posix() for p in (CORPUS / "data/geospatial").glob("*.parquet")}
ALP = "data/alp_extended.zstd.parquet"
FILE_GROUPS = {"data/file_reference.parquet", "data/file_reference_shapes.parquet"}
VECTORS = {f"data/finite_vector_v{v}.parquet" for v in (1, 2)}
EMPTY_PAGES = {f"data/empty_data_pages_v{v}.parquet" for v in (1, 2)}
LEGACY_MAP = "data/incorrect_map_schema.parquet"
ARROW_FIXTURES = SHREDDED | GEO | {"bad_data/ARROW-GH-43605.parquet"} | {f"data/{name}.parquet" for name in (
    "delta_byte_array", "delta_encoding_optional_column", "delta_encoding_required_column",
    "alltypes_tiny_pages", "datapage_v2.snappy", "list_columns", "map_no_value",
    "nested_lists.snappy", "nested_maps.snappy", "nonnullable.impala", "null_list",
    "nullable.impala", "nulls.snappy", "old_list_structure", "repeated_primitive_no_list",
    "hadoop_lz4_compressed", "hadoop_lz4_compressed_larger", "non_hadoop_lz4_compressed",
    "concatenated_gzip_members", "data_index_bloom_encoding_stats",
    "byte_stream_split_extended.gzip", "rle_boolean_encoding",
    "delta_length_byte_array", "byte_stream_split.zstd", "nested_structs.rust",
    "page_v2_empty_compressed",
    "column_chunk_key_value_metadata", "datapage_v1-snappy-compressed-checksum",
    "datapage_v1-uncompressed-checksum",
    "alltypes_tiny_pages_plain", "binary", "binary_truncated_min_max", "bson",
    "byte_array_decimal", "datapage_v2_empty_datapage.snappy", "delta_binary_packed",
    "dict-page-offset-zero", "fixed_length_byte_array", "fixed_length_decimal",
    "fixed_length_decimal_legacy", "int32_decimal", "int64_decimal",
    "int32_with_null_pages", "json", "lz4_raw_compressed", "lz4_raw_compressed_larger",
    "overflow_i16_page_cnt", "alltypes_dictionary", "alltypes_plain", "alltypes_plain.snappy",
    "data_index_bloom_encoding_with_length", "int96_from_spark", "int96_timestamp_order",
    "plain-dict-uncompressed-checksum", "rle-dict-snappy-checksum", "sort_columns",
    "unknown-logical-type", "single_nan", "nan_in_stats", "floating_orders_nan_count",
    "float16_nonzeros_and_nans", "float16_zeros_and_nans",
)}


PHYSICAL = VECTORS | FILE_GROUPS | EMPTY_PAGES | {ALP, LEGACY_MAP} | ARROW_FIXTURES


def rewrite(src, dst):
    subprocess.run([PQR, "physical", src, dst], check=True, timeout=10)
    return pq.read_table(dst)


class Physical(unittest.TestCase):
    def test_physical_fixtures(self):
        self.assertEqual(len(SHREDDED), 137)
        self.assertEqual(len(GEO), 10)
        with tempfile.TemporaryDirectory() as d:
            for name in sorted(ARROW_FIXTURES):
                with self.subTest(file=name):
                    path = CORPUS / name
                    result = rewrite(path, Path(d) / "out")
                    original = pq.read_table(path)
                    self.assertEqual(result.schema, original.schema)
                    if name in GEO or name in SHREDDED or name == "data/bson.parquet":
                        src = pq.ParquetFile(path).schema
                        dst = pq.ParquetFile(Path(d) / "out").schema
                        self.assertTrue(src.equals(dst))
                    for a, b in zip(result.columns, original.columns):
                        if pa.types.is_floating(a.type):
                            # NaNs compare unequal. Compare non-null bit patterns instead.
                            self.assertTrue(a.is_null().equals(b.is_null()))
                            self.assertEqual(a.drop_null().combine_chunks().buffers()[1].to_pybytes(),
                                             b.drop_null().combine_chunks().buffers()[1].to_pybytes())
                        else:
                            self.assertTrue(a.equals(b))

    def test_rewrite_empty_pages(self):
        # The pinned PyArrow reader stops at the initial zero-value page.
        # Use the Apache fixture's documented rows as an independent oracle.
        with tempfile.TemporaryDirectory() as d:
            for name in sorted(EMPTY_PAGES):
                result = rewrite(CORPUS / name, Path(d) / "out")
                self.assertEqual(result.to_pydict(), {"int64": [1, 2, 3]})

    def test_corrupt_dictionary_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            path = CORPUS / "data/rle-dict-uncompressed-corrupt-checksum.parquet"
            dst = Path(d) / "out"
            result = subprocess.run([PQR, "physical", path, dst], capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 1)
            self.assertIn(b"page checksum mismatch", result.stderr)
            self.assertFalse(dst.exists())

    def test_physical_types(self):
        table = pa.table({
            "bit": pa.array([True, False, None] * 31),
            "i32": pa.array([-2**31, None, 2**31 - 1] * 31, pa.int32()),
            "i64": pa.array([None, -2**63, 2**63 - 1] * 31),
            "legacy": pa.array([1, -7, None] * 31, pa.timestamp("ns")),
            "f": pa.array([0.25, -0.0, None] * 31, pa.float32()),
            "d": pa.array([float("inf"), None, -0.0] * 31),
            "bytes": pa.array([b"", None, b"\x00\xff"] * 31),
            "fixed": pa.array([None, b"abc", b"\x00\x00\xff"] * 31, pa.binary(3)),
        })
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            for version in ("1.0", "2.0"):
                for rows in (0, 93):
                    pq.write_table(table.slice(0, rows), src, use_dictionary=False,
                                   use_deprecated_int96_timestamps=True,
                                   row_group_size=11, data_page_version=version)
                    result = rewrite(src, dst)
                    self.assertEqual(pq.ParquetFile(dst).schema.column(3).physical_type, "INT96")
                    self.assertTrue(result.equals(table.slice(0, rows)))
                    if rows:
                        for col in ("d", "f"):
                            self.assertEqual(result[col].drop_null().combine_chunks().buffers()[1].to_pybytes(),
                                             table[col].drop_null().combine_chunks().buffers()[1].to_pybytes())

    def test_physical_split(self):
        table = pa.table({"a": [1.25, -9.5, None], "b": pa.array([b"12", b"34", None], pa.binary(2))})
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            pq.write_table(table, src, column_encoding="BYTE_STREAM_SPLIT", use_dictionary=False)
            self.assertTrue(rewrite(src, dst).equals(table))

    def test_delta_bytes(self):
        items = [b"prefix" + (i // 5).to_bytes(2, "big") if i % 8 else None for i in range(1031)]
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            for enc in ("DELTA_LENGTH_BYTE_ARRAY", "DELTA_BYTE_ARRAY"):
                types = [pa.binary(), pa.binary(8)] if enc == "DELTA_BYTE_ARRAY" else [pa.binary()]
                for typ in types:
                    with self.subTest(encoding=enc, typ=typ):
                        table = pa.table({"a": pa.array(items, typ), "b": pa.array([None] * len(items), typ)})
                        pq.write_table(table, src, use_dictionary=False, column_encoding=enc,
                                       data_page_version="2.0", row_group_size=257)
                        self.assertTrue(rewrite(src, dst).equals(table))

    def test_nested(self):
        table = pa.table({
            "lists": pa.array([None, [], [None], [[], [None, 0]], [[1, 2], []]] * 65,
                              pa.list_(pa.list_(pa.int32()))),
            "maps": pa.array([None, [], [("abc", None)], [("x", 1), ("y", 2)], []] * 65,
                             pa.map_(pa.string(), pa.int64())),
            "structs": pa.array([None, {"a": None}, {"a": True}, None, {"a": False}] * 65),
        })
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            for version in ("1.0", "2.0"):
                for dictionary in (False, True):
                    with self.subTest(version=version, dictionary=dictionary):
                        pq.write_table(table, src, row_group_size=103, data_page_size=64,
                                       write_batch_size=8, data_page_version=version,
                                       use_dictionary=dictionary, write_page_checksum=True)
                        self.assertTrue(rewrite(src, dst).equals(table))

    def test_write_encodings(self):
        from conformance.test_encodings import integers
        table = integers()
        items = [b"prefix" + (i // 5).to_bytes(2, "big") if i % 8 else None for i in range(len(table))]
        table = table.append_column("fixed", pa.array(items, pa.binary(8)))
        table = table.append_column("bin", pa.array(items, pa.binary()))
        table = table.append_column("float", pa.array([i / 128 for i in range(len(table))]))
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            pq.write_table(table, src)
            for mode, encodings in [
                ("dict", {0: "RLE_DICTIONARY", 1: "RLE_DICTIONARY", 4: "RLE_DICTIONARY", 5: "RLE_DICTIONARY"}),
                ("split", {0: "BYTE_STREAM_SPLIT", 3: "BYTE_STREAM_SPLIT", 5: "BYTE_STREAM_SPLIT"}),
                ("delta", {0: "DELTA_BINARY_PACKED", 3: "DELTA_BYTE_ARRAY", 4: "DELTA_BYTE_ARRAY"}),
                ("length", {4: "DELTA_LENGTH_BYTE_ARRAY"}),
            ]:
                with self.subTest(mode=mode):
                    subprocess.run([PQR, f"physical-{mode}", src, dst], check=True, timeout=10)
                    group = pq.ParquetFile(dst).metadata.row_group(0)
                    for index, encoding in encodings.items():
                        self.assertIn(encoding, group.column(index).encodings)
                    self.assertTrue(pq.read_table(dst).equals(table))
                    self.assertTrue(rewrite(dst, src.with_name("again")).equals(table))

    def test_zstd_tables(self):
        import random
        rng = random.Random(123)
        values = [rng.randbytes(128).hex() if i % 3 else "x" * 256 for i in range(3000)]
        table = pa.table({"strings": values, "constant": [0] * len(values)})
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            for level in (1, 5, 12):
                pq.write_table(table, src, use_dictionary=False, compression="zstd",
                               compression_level=level, data_page_size=2**20)
                self.assertTrue(rewrite(src, dst).equals(table))

    def test_apache_alp(self):
        # Apache provides identical PLAIN columns as bit-level oracles.
        path = CORPUS / ALP
        ref = pq.ParquetFile(path).read(columns=["float_plain", "double_plain"])
        with tempfile.TemporaryDirectory() as d:
            result = rewrite(path, Path(d) / "plain")
            self.assertEqual(result.shape, (9032, 8))
            for name in result.column_names:
                a = result[name]
                b = ref[name.split("_")[0] + "_plain"]
                self.assertTrue(a.is_null().equals(b.is_null()))
                self.assertEqual(a.drop_null().combine_chunks().buffers()[1].to_pybytes(),
                                 b.drop_null().combine_chunks().buffers()[1].to_pybytes())

    def test_large_brotli_map(self):
        import struct

        def runs(*pairs):
            return b"".join(struct.pack("<QB", n, b) for n, b in pairs) + bytes(8)

        # The two map keys are each 1 GiB of "a". Compare the entire leaf
        # via a lossless byte run representation, including levels and lengths.
        src = CORPUS / "data/large_string_map.brotli.parquet"
        page = 2**30 + 4
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "runs"
            limited = subprocess.run([PQR, "physical", src, dst], capture_output=True, timeout=10)
            self.assertEqual(limited.returncode, 1)
            self.assertIn(b"invalid uncompressed size", limited.stderr)
            self.assertFalse(dst.exists())
            subprocess.run([PQR, "physical-runs", src, dst, str(page + 128), str(2 * page)],
                           check=True, timeout=120)
            key = [(3, 0), (1, 64), (2**30, 97)]
            value = [(1, 1), (3, 0)]
            expected = (struct.pack("<Q", 2) + runs((2, 0)) + runs((2, 2)) + runs(*(key * 2))
                        + runs((2, 0)) + runs((2, 3)) + runs(*(value * 2)))
            self.assertEqual(dst.read_bytes(), expected)

    def test_custom_physical_limits(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "dictionary", Path(d) / "runs"
            pq.write_table(pa.table({"v": [b"a" * 32] * 64}), src, use_dictionary=True, compression=None)
            for page, output, error in (
                (35, 4096, b"invalid uncompressed size"),
                (4096, 2303, b"dictionary expansion limit"),
            ):
                result = subprocess.run([PQR, "physical-runs", src, dst, str(page), str(output)],
                                        capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 1)
                self.assertIn(error, result.stderr)
                self.assertFalse(dst.exists())
            subprocess.run([PQR, "physical-runs", src, dst, "4096", "2304"], check=True, timeout=5)
            self.assertTrue(dst.stat().st_size)

    def test_legacy_writes(self):
        from conformance.test_matrix import java
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            table = pa.table({"c0": [1, None, -8, 15, None]})
            pq.write_table(table, src, compression=None)
            subprocess.run([PQR, "physical-legacy-levels", src, dst], check=True, timeout=5)
            self.assertEqual(dst.read_bytes()[21], 0b10110000)
            self.assertIn("BIT_PACKED", pq.ParquetFile(dst).metadata.row_group(0).column(0).encodings)
            self.assertTrue(rewrite(dst, src).equals(table))
            table = pa.table({"nested": pa.array([[1, None, 2], [], None, [3, 3], [None]] * 57,
                                                 pa.list_(pa.int64())),
                              "binary": [b"", b"foo", b"bar", None, b"foo"] * 57})
            pq.write_table(table, src, compression=None)
            for mode, label in (("dict", "PLAIN_DICTIONARY"), ("levels", "BIT_PACKED")):
                with self.subTest(mode=mode):
                    subprocess.run([PQR, "physical-legacy-" + mode, src, dst], check=True, timeout=5)
                    group = pq.ParquetFile(dst).metadata.row_group(0)
                    for i in range(group.num_columns):
                        self.assertIn(label, group.column(i).encodings)
                    if mode == "dict":
                        self.assertTrue(pq.read_table(dst).equals(table))
                    else:
                        # The Java implementation reads deprecated V1 levels
                        # MSB first. PyArrow 23 disagrees on this nested case.
                        java("compare", src, dst)
                    self.assertTrue(rewrite(dst, Path(d) / "modern").equals(table))

    def test_legacy_optional_map_key(self):
        # Presto's optional map keys violate the MAP schema. For a physical
        # oracle, remove only the two group labels from copies of each footer.
        # The key itself stays optional and the level streams are untouched.
        expected = [{"my_map": {"key_value": [{"key": "parent", "value": "another"},
                                            {"key": "name", "value": "report"}]}}]
        with tempfile.TemporaryDirectory() as d:
            src = CORPUS / LEGACY_MAP
            dst = Path(d) / "out"
            subprocess.run([PQR, "physical", src, dst], timeout=5, check=True)
            for path in (src, dst):
                data = path.read_bytes()
                start = len(data) - 8 - int.from_bytes(data[-8:-4], "little")
                footer = data[start:-8]
                for field, labels in ((b"my_map\x15\x02", b"\x15\x02L,\0\0"),
                                      (b"key_value\x15\x04", b"\x15\x04")):
                    annotated = field + labels + b"\0"
                    self.assertEqual(footer.count(annotated), 1)
                    footer = footer.replace(annotated, field + b"\0")
                plain = data[:start] + footer + len(footer).to_bytes(4, "little") + b"PAR1"
                self.assertEqual(pq.ParquetFile(pa.BufferReader(plain)).read().to_pylist(), expected)
