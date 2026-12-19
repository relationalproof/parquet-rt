# Compatibility

The [matrix test](../conformance/test_matrix.py) exchanges two columns of 257
signed INT64 values including extrema and zero. All five writers use PLAIN
and no compression. DuckDB emits optional columns with all values present.
These cells reflect this fixture only.

| Writer ↓ / Reader → | rattle | arrow-rs | duckdb | pyarrow | java |
|---|---|---|---|---|---|
| rattle | pass | pass | pass | pass | pass |
| arrow-rs | pass | pass | pass | pass | pass |
| duckdb | pass | pass | pass | pass | pass |
| pyarrow | pass | pass | pass | pass | pass |
| java | pass | pass | pass | pass | pass |

## Apache corpus

[Pinned corpus](https://github.com/apache/parquet-testing/tree/dd09f3582a7aa86ad6cc6d8445972c845b7b9698). Scanned 261 .parquet and .parquet.encrypted files.
236 distinct files have passing value checks, excluding invalid binary Variant payloads.
Both keyless APIs scan all files. The default physical rewrite accounts for 218 checks.
The [provider tests](../conformance/test_crypto.py) compare 14 encrypted files
with parquet-java, including the external key fixture. These use public test keys.
The comparison checks every leaf value and repetition count, including binary and float bits.
The [opt-in compatibility checks](../conformance/test_compatible.py) cover 3 more files.
These verify INT32 bytes under an invalid UUID label, 96-bit physical timestamp values
and a zero file count with six rows in its group. The strict reader still rejects these files.
The [large map check](../conformance/test_physical.py) raises the physical reader limits
and checks all bytes and levels using lossless runs. It does not rewrite the 2 GiB column.
For incorrect_map_schema, copies of both footers omit MAP group labels so PyArrow can
compare the stored optional keys and values. This does not validate the input MAP schema.
The zero-bit dictionary fixture ARROW-GH-43605 is compared against PyArrow.
For FILE and FINITE_VECTOR, the [annotation tests](../conformance/test_annotations.py) check
the tags and compare values as structs or lists in copies with the new logical tags removed.
The [shredding tests](../conformance/test_shredding.py) reconstruct 124 Variant files in strict mode
and seven more in opt-in recovery. Six expected errors fail both modes. Together the readable files
match all 137 Apache binary reference records and one absent Parquet group. The strict cases
also round-trip through the unshredded writer with byte comparisons via PyArrow.
The [typed Variant writer](../conformance/test_shred_writer.py) also re-shreds the 124 strict cases.
PyArrow reads every output and independently compares typed columns on 34 scalar cases.
Another 14 negative fixtures have byte-for-byte checks of both binary columns after rewrite.
The [Variant validator](../conformance/test_variant.py) accepts 137 binary reference
records and rejects all 14 invalid metadata/value pairs extracted from unannotated binary columns.
Both APIs have explicit corrupt-page CRC rejection checks.
Both bad CRC files and 9 other malformed files have pinned physical rejection tests.
A pinned error records the observed failure path. It may precede the reported upstream defect.
Rejection alone does not establish correct error handling for a format feature.

| File | Integer API | Physical rewrite |
|---|---|---|
| `bad_data/ARROW-GH-41317.parquet` | rejected — nested schema | rejection checked — wrong page header |
| `bad_data/ARROW-GH-41321.parquet` | rejected — nested schema | rejection checked — truncated input |
| `bad_data/ARROW-GH-43605.parquet` | rejected — unsupported logical or nested type | values checked |
| `bad_data/ARROW-GH-45185.parquet` | rejected — nested schema | rejection checked — chunk or V2 page begins inside a record |
| `bad_data/ARROW-GH-47662.parquet` | rejected — expected flat INT32 or INT64 | rejection checked — truncated input |
| `bad_data/ARROW-RS-GH-11261-FLBA-DICT.parquet` | rejected — nested schema | rejection checked — invalid PLAIN dictionary |
| `bad_data/ARROW-RS-GH-6229-DICTHEADER.parquet` | rejected — expected flat INT32 or INT64 | rejection checked — missing or invalid required field |
| `bad_data/ARROW-RS-GH-6229-LEVELS.parquet` | rejected — nested schema | rejection checked — inconsistent page size |
| `bad_data/PARQUET-1481.parquet` | rejected — negative metadata integer | rejection checked — negative metadata integer |
| `bad_data/variants/duplicate_field_offsets.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/field_id_out_of_range.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/int_overflow_in_bounds_check.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/malformed_child_inside_well_formed_parent.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/negative_dictionary_size.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/out_of_range_child_offset.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/out_of_range_dictionary_size.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/out_of_range_element_count.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/over_deep_nested_children.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/oversized_primitive_size.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/short_string_length_exceeds_buffer.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/truncated_primitive_size.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/unknown_primitive_type.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `bad_data/variants/variant_version_2_header.parquet` | rejected — expected flat INT32 or INT64 | binary values checked, Variant validator rejected payload |
| `data/aes256/encrypt_columns_and_footer.parquet.encrypted` | rejected — invalid Parquet magic | keyless rejection, values checked with provider |
| `data/aes256/encrypt_columns_and_footer_ctr.parquet.encrypted` | rejected — invalid Parquet magic | keyless rejection, values checked with provider |
| `data/aes256/encrypt_columns_and_footer_disable_aad_storage.parquet.encrypted` | rejected — invalid Parquet magic | keyless rejection, values checked with provider |
| `data/aes256/encrypt_columns_plaintext_footer.parquet.encrypted` | rejected — nested schema | keyless rejection, values checked with provider |
| `data/aes256/uniform_encryption.parquet.encrypted` | rejected — invalid Parquet magic | keyless rejection, values checked with provider |
| `data/alltypes_dictionary.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/alltypes_plain.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/alltypes_plain.snappy.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/alltypes_tiny_pages.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/alltypes_tiny_pages_plain.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/alp_extended.zstd.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/binary.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/binary_truncated_min_max.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/bson.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/byte_array_decimal.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/byte_stream_split.zstd.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/byte_stream_split_extended.gzip.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/column_chunk_key_value_metadata.parquet` | values checked | values checked |
| `data/concatenated_gzip_members.parquet` | rejected — unsupported logical or nested type | values checked |
| `data/data_index_bloom_encoding_stats.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/data_index_bloom_encoding_with_length.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/datapage_v1-corrupt-checksum.parquet` | CRC rejection checked | CRC rejection checked |
| `data/datapage_v1-snappy-compressed-checksum.parquet` | values checked | values checked |
| `data/datapage_v1-uncompressed-checksum.parquet` | values checked | values checked |
| `data/datapage_v2.snappy.parquet` | rejected — nested schema | values checked |
| `data/datapage_v2_empty_datapage.snappy.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/delta_binary_packed.parquet` | values checked | values checked |
| `data/delta_byte_array.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/delta_encoding_optional_column.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/delta_encoding_required_column.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/delta_length_byte_array.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/dict-page-offset-zero.parquet` | values checked | values checked |
| `data/empty_data_pages_v1.parquet` | values checked | values checked |
| `data/empty_data_pages_v2.parquet` | values checked | values checked |
| `data/encrypt_columns_and_footer.parquet.encrypted` | rejected — invalid Parquet magic | keyless rejection, values checked with provider |
| `data/encrypt_columns_and_footer_aad.parquet.encrypted` | rejected — invalid Parquet magic | keyless rejection, values checked with provider |
| `data/encrypt_columns_and_footer_bloom_filter.parquet.encrypted` | rejected — invalid Parquet magic | keyless rejection, values checked with provider |
| `data/encrypt_columns_and_footer_ctr.parquet.encrypted` | rejected — invalid Parquet magic | keyless rejection, values checked with provider |
| `data/encrypt_columns_and_footer_disable_aad_storage.parquet.encrypted` | rejected — invalid Parquet magic | keyless rejection, values checked with provider |
| `data/encrypt_columns_plaintext_footer.parquet.encrypted` | rejected — expected flat INT32 or INT64 | keyless rejection, values checked with provider |
| `data/encrypt_columns_plaintext_footer_ctr.parquet.encrypted` | rejected — expected flat INT32 or INT64 | keyless rejection, values checked with provider |
| `data/external_key_material_java.parquet.encrypted` | rejected — invalid Parquet magic | keyless rejection, values checked with provider |
| `data/file_reference.parquet` | rejected — nested schema | values checked |
| `data/file_reference_shapes.parquet` | rejected — nested schema | values checked |
| `data/finite_vector_v1.parquet` | rejected — nested schema | values checked |
| `data/finite_vector_v2.parquet` | rejected — nested schema | values checked |
| `data/fixed_length_byte_array.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/fixed_length_decimal.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/fixed_length_decimal_legacy.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/flba12_timestamp.parquet` | rejected — expected flat INT32 or INT64 | strict rejection, values checked with compatibility reader |
| `data/float16_nonzeros_and_nans.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/float16_zeros_and_nans.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/floating_orders_nan_count.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/geospatial/crs-arbitrary-value.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/geospatial/crs-default.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/geospatial/crs-geography.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/geospatial/crs-projjson.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/geospatial/crs-srid.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/geospatial/geography-lines.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/geospatial/geography-points.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/geospatial/geography-polygons.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/geospatial/geospatial-with-nan.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/geospatial/geospatial.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/hadoop_lz4_compressed.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/hadoop_lz4_compressed_larger.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/incorrect_map_schema.parquet` | rejected — nested schema | values checked |
| `data/int32_decimal.parquet` | rejected — unsupported logical or nested type | values checked |
| `data/int32_with_null_pages.parquet` | values checked | values checked |
| `data/int32_with_uuid_logical_type.parquet` | rejected — unsupported logical or nested type | strict rejection, values checked with compatibility reader |
| `data/int64_decimal.parquet` | rejected — unsupported logical or nested type | values checked |
| `data/int96_from_spark.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/int96_timestamp_order.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/json.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/large_string_map.brotli.parquet` | rejected — nested schema | default limit exceeded, values checked with raised limits |
| `data/list_columns.parquet` | rejected — nested schema | values checked |
| `data/lz4_raw_compressed.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/lz4_raw_compressed_larger.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/map_no_value.parquet` | rejected — nested schema | values checked |
| `data/nan_in_stats.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/nation.dict-malformed.parquet` | rejected — expected flat INT32 or INT64 | rejection checked — invalid uncompressed size |
| `data/nested_lists.snappy.parquet` | rejected — nested schema | values checked |
| `data/nested_maps.snappy.parquet` | rejected — nested schema | values checked |
| `data/nested_structs.rust.parquet` | rejected — nested schema | values checked |
| `data/non_hadoop_lz4_compressed.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/nonnullable.impala.parquet` | rejected — nested schema | values checked |
| `data/null_list.parquet` | rejected — nested schema | values checked |
| `data/nullable.impala.parquet` | rejected — nested schema | values checked |
| `data/nulls.snappy.parquet` | rejected — nested schema | values checked |
| `data/old_list_structure.parquet` | rejected — nested schema | values checked |
| `data/overflow_i16_page_cnt.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/page_v2_empty_compressed.parquet` | values checked | values checked |
| `data/plain-dict-uncompressed-checksum.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/repeated_no_annotation.parquet` | rejected — nested schema | strict rejection, values checked with compatibility reader |
| `data/repeated_primitive_no_list.parquet` | rejected — nested schema | values checked |
| `data/rle-dict-snappy-checksum.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/rle-dict-uncompressed-corrupt-checksum.parquet` | rejected — expected flat INT32 or INT64 | CRC rejection checked |
| `data/rle_boolean_encoding.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/single_nan.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/sort_columns.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `data/uniform_encryption.parquet.encrypted` | rejected — invalid Parquet magic | keyless rejection, values checked with provider |
| `data/unknown-logical-type.parquet` | rejected — expected flat INT32 or INT64 | values checked |
| `shredded_variant/case-001.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-002.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-004.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-005.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-006.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-007.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-008.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-009.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-010.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-011.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-012.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-013.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-014.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-015.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-016.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-017.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-018.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-019.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-020.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-021.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-022.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-023.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-024.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-025.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-026.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-027.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-028.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-029.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-030.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-031.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-032.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-033.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-034.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-035.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-036.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-037.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-038.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-039.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-040.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-041-INVALID.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-042.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-043-INVALID.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-044.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-045.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-046.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-047.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-048.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-049.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-050.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-051.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-052.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-053.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-054.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-055.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-056.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-057.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-058.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-059.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-060.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-061.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-062.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-063.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-064.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-065.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-066.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-067.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-068.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-069.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-070.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-071.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-072.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-073.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-074.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-075.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-076.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-077.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-078.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-079.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-080.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-081.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-082.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-083.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-084-INVALID.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-085.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-086.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-087.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-088.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-089.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-090.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-091.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-092.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-093.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-094.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-095.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-096.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-097.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-098.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-099.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-100.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-101.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-102.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-103.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-104.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-105.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-106.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-107.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-108.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-109.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-110.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-111.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-112.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-113.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-114.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-115.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-116.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-117.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-118.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-119.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-120.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-121.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-122.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-123.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-124.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-125-INVALID.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-126.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-127.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-128.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-129.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-130.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-131-INVALID.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-132-INVALID.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-133.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-134.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-135.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-136.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-137.parquet` | rejected — nested schema | values checked |
| `shredded_variant/case-138-INVALID.parquet` | rejected — nested schema | values checked |
