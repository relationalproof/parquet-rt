# Feature evidence

Reference [parquet-format 2.14.0](https://github.com/apache/parquet-format/blob/04d56f291ff963e98bc37ab8100e2fc133ff583c/src/main/thrift/parquet.thrift).
The inventory includes every member of 69 Thrift declarations.
Of 239 enum values, union arms and struct fields, 239 have linked read tests
and 239 have linked write tests. Each link covers the **tested subset** only.
An empty marker struct contributes no fields. Counts include legacy features and
do not measure a percentage of the full standard. See [scope](../README.md).

[features.toml](../conformance/features.toml) maps each member to passing tests.
[Selected format behaviors](behavior.md) lists examples from the prose chapters separately.
RLE examples include hybrid repetition and definition levels. Deprecated V1
BIT_PACKED writes are checked against parquet-java. PyArrow 23 returns different
values for the nested legacy fixture. Annotation links
cover schema parsing, physical-type checks and preservation during rewrite.
They do not establish logical value conversion, validation of individual
values, all container layouts, or all combinations.
INDEX_PAGE evidence covers an opaque envelope, root offset and CRC. Thrift
leaves its payload unspecified. It does not establish page index lookup.
Encryption entries exercise encrypted V1 pages. [Additional tests](../conformance/test_crypto.py)
cover signed footers and indexed PyArrow V2. The [auxiliary module tests](../conformance/test_crypto_aux.py)
check page indexes, Bloom headers and bitsets with parquet-java in both
directions and reject damaged modules. See [provider requirements and limits](../README.md#modular-encryption).
The [IDL checks](../conformance/test_idl.py) parse wire fields independently.
Some read links check the resulting values after decoding. Property rewrites
copy supported statistics and sorting metadata from trusted row groups.
The V2 integer writer emits ColumnIndex statistics. The [compact index tests](../conformance/test_compact_index.py)
check mixed INT64 columns, all-null pages and Bloom filters after dictionary
fallback. DuckDB probes the nullable column and arrow-rs checks the required column.
The [indexed LIST tests](../conformance/test_list.py)
check signed bounds, page locations and level histograms against source rows,
including mixed dictionary and PLAIN pages. The physical V2
rewriter offers either inline statistics or indexes. The latter test checks
single-page chunks, byte-array lengths, NaN counts and missing bounds.
The [scan tests](../conformance/test_scan.py) check signed and unsigned
integers, temporal values and integer-backed decimals, skipped CRCs and
Bloom false positives. The [physical scan tests](../conformance/test_scan_physical.py)
check binary and decimal comparisons, numeric floating-point ranges, signed
zeros, all 65,536 binary16 patterns, bit-exact NaN selection and row positions
in nullable structs. They also cover BOOLEAN and signed INT96 ordering.
The [repeated scans](../conformance/test_scan_repeated.py) check nested
LIST and MAP values, level histograms and original file row numbers.
The [UINT64 comparison](../conformance/test_scan_bench.py) for required
columns and nullable LIST elements checks decoded and skipped page counts and exact rows against typed arrow-rs.
Pruning assumes truthful metadata.
File paths are tested only in conventional multi-file summaries. The reader
does not fetch external data. No entry proves complete behavioral coverage.

| Member | Declaration | Reader evidence | Writer evidence |
|---|---|---|---|
| `Type.BOOLEAN` | enum | [test_physical_types](../conformance/test_physical.py) | [test_physical_types](../conformance/test_physical.py) |
| `Type.INT32` | enum | [test_apache_int32_checksums](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `Type.INT64` | enum | [test_five_engines](../conformance/test_matrix.py) | [test_five_engines](../conformance/test_matrix.py) |
| `Type.INT96` | enum | [test_physical_types](../conformance/test_physical.py) | [test_physical_types](../conformance/test_physical.py) |
| `Type.FLOAT` | enum | [test_physical_types](../conformance/test_physical.py) | [test_physical_types](../conformance/test_physical.py) |
| `Type.DOUBLE` | enum | [test_physical_types](../conformance/test_physical.py) | [test_physical_types](../conformance/test_physical.py) |
| `Type.BYTE_ARRAY` | enum | [test_physical_types](../conformance/test_physical.py) | [test_physical_types](../conformance/test_physical.py) |
| `Type.FIXED_LEN_BYTE_ARRAY` | enum | [test_physical_types](../conformance/test_physical.py) | [test_physical_types](../conformance/test_physical.py) |
| `FieldRepetitionType.REQUIRED` | enum | [test_empty_pages](../conformance/test_pages.py) | [test_five_engines](../conformance/test_matrix.py) |
| `FieldRepetitionType.OPTIONAL` | enum | [test_null_page](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `FieldRepetitionType.REPEATED` | enum | [test_nested](../conformance/test_physical.py) | [test_nested](../conformance/test_physical.py) |
| `LogicalType.STRING` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.MAP` | union | [schema only · test_nested](../conformance/test_physical.py) | [schema only · test_nested](../conformance/test_physical.py) |
| `LogicalType.LIST` | union | [schema only · test_nested](../conformance/test_physical.py) | [schema only · test_nested](../conformance/test_physical.py) |
| `LogicalType.ENUM` | union | [schema only · test_legacy_labels](../conformance/test_annotations.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `LogicalType.DECIMAL` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.DATE` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.TIME` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.TIMESTAMP` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.INTEGER` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.UNKNOWN` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.JSON` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.BSON` | union | [schema only · test_physical_fixtures](../conformance/test_physical.py) | [schema only · test_physical_fixtures](../conformance/test_physical.py) |
| `LogicalType.UUID` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.FLOAT16` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.VARIANT` | union | [schema only · test_physical_fixtures](../conformance/test_physical.py) | [schema only · test_physical_fixtures](../conformance/test_physical.py) |
| `LogicalType.GEOMETRY` | union | [schema only · test_physical_fixtures](../conformance/test_physical.py) | [schema only · test_physical_fixtures](../conformance/test_physical.py) |
| `LogicalType.GEOGRAPHY` | union | [schema only · test_physical_fixtures](../conformance/test_physical.py) | [schema only · test_physical_fixtures](../conformance/test_physical.py) |
| `LogicalType.FILE` | union | [schema only · test_file_groups](../conformance/test_annotations.py) | [schema only · test_file_groups](../conformance/test_annotations.py) |
| `ConvertedType.UTF8` | enum | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.MAP` | enum | [schema only · test_legacy_groups](../conformance/test_annotations.py) | [schema only · test_legacy_groups](../conformance/test_annotations.py) |
| `ConvertedType.MAP_KEY_VALUE` | enum | [schema only · test_legacy_groups](../conformance/test_annotations.py) | [schema only · test_legacy_groups](../conformance/test_annotations.py) |
| `ConvertedType.LIST` | enum | [schema only · test_legacy_groups](../conformance/test_annotations.py) | [schema only · test_legacy_groups](../conformance/test_annotations.py) |
| `ConvertedType.ENUM` | enum | [schema only · test_legacy_labels](../conformance/test_annotations.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `ConvertedType.DECIMAL` | enum | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.DATE` | enum | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.TIME_MILLIS` | enum | [schema only · test_legacy_labels](../conformance/test_annotations.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `ConvertedType.TIME_MICROS` | enum | [schema only · test_legacy_labels](../conformance/test_annotations.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `ConvertedType.TIMESTAMP_MILLIS` | enum | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.TIMESTAMP_MICROS` | enum | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.UINT_8` | enum | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.UINT_16` | enum | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.UINT_32` | enum | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.UINT_64` | enum | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.INT_8` | enum | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.INT_16` | enum | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.INT_32` | enum | [schema only · test_legacy_labels](../conformance/test_annotations.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `ConvertedType.INT_64` | enum | [schema only · test_five_engines](../conformance/test_matrix.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `ConvertedType.JSON` | enum | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.BSON` | enum | [schema only · test_physical_fixtures](../conformance/test_physical.py) | [schema only · test_physical_fixtures](../conformance/test_physical.py) |
| `ConvertedType.INTERVAL` | enum | [schema only · test_legacy_labels](../conformance/test_annotations.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `Encoding.PLAIN` | enum | [test_five_engines](../conformance/test_matrix.py) | [test_five_engines](../conformance/test_matrix.py) |
| `Encoding.PLAIN_DICTIONARY` | enum | [test_legacy_dictionary](../conformance/test_encodings.py) | [test_legacy_writes](../conformance/test_physical.py) |
| `Encoding.RLE` | enum | [test_nullable_round_trips](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `Encoding.BIT_PACKED` | enum | [test_packed_levels](../conformance/test_wire.py) | [test_legacy_writes](../conformance/test_physical.py) |
| `Encoding.DELTA_BINARY_PACKED` | enum | [test_delta_binary_packed](../conformance/test_encodings.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.DELTA_LENGTH_BYTE_ARRAY` | enum | [test_delta_bytes](../conformance/test_physical.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.DELTA_BYTE_ARRAY` | enum | [test_delta_bytes](../conformance/test_physical.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.RLE_DICTIONARY` | enum | [test_dictionary](../conformance/test_encodings.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.BYTE_STREAM_SPLIT` | enum | [test_byte_stream_split](../conformance/test_encodings.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.ALP` | enum | [test_apache_alp](../conformance/test_physical.py) | [test_write_alp](../conformance/test_alp.py) |
| `CompressionCodec.UNCOMPRESSED` | enum | [test_five_engines](../conformance/test_matrix.py) | [test_five_engines](../conformance/test_matrix.py) |
| `CompressionCodec.SNAPPY` | enum | [test_apache_snappy](../conformance/test_encodings.py) | [test_write_compressed](../conformance/test_writer.py) |
| `CompressionCodec.GZIP` | enum | [test_gzip](../conformance/test_encodings.py) | [test_write_compressed](../conformance/test_writer.py) |
| `CompressionCodec.LZO` | enum | [test_lzo_read](../conformance/test_lzo.py) | [test_lzo_write](../conformance/test_lzo.py) |
| `CompressionCodec.BROTLI` | enum | [test_brotli](../conformance/test_encodings.py) | [test_write_compressed](../conformance/test_writer.py) |
| `CompressionCodec.LZ4` | enum | [test_physical_fixtures](../conformance/test_physical.py) | [test_legacy_lz4_write](../conformance/test_writer.py) |
| `CompressionCodec.ZSTD` | enum | [test_zstd](../conformance/test_encodings.py) | [test_write_compressed](../conformance/test_writer.py) |
| `CompressionCodec.LZ4_RAW` | enum | [test_block_codecs](../conformance/test_encodings.py) | [test_write_compressed](../conformance/test_writer.py) |
| `PageType.DATA_PAGE` | enum | [test_empty_pages](../conformance/test_pages.py) | [test_five_engines](../conformance/test_matrix.py) |
| `PageType.INDEX_PAGE` | enum | [test_skip_index_page](../conformance/test_wire.py) | [test_write_index_page](../conformance/test_wire.py) |
| `PageType.DICTIONARY_PAGE` | enum | [test_dictionary](../conformance/test_encodings.py) | [test_write_encodings](../conformance/test_physical.py) |
| `PageType.DATA_PAGE_V2` | enum | [test_empty_pages](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `ColumnOrder.TYPE_ORDER` | union | [test_footer_details](../conformance/test_metadata.py) | [test_write_indexes](../conformance/test_writer.py) |
| `ColumnOrder.IEEE_754_TOTAL_ORDER` | union | [test_column_orders](../conformance/test_metadata.py) | [test_total_order_page_bounds](../conformance/test_bound_orders.py) |
| `ColumnOrder.INT96_TIMESTAMP_ORDER` | union | [test_column_orders](../conformance/test_metadata.py) | [test_int96_page_bounds](../conformance/test_bound_orders.py) |
| `EncryptionAlgorithm.AES_GCM_V1` | union | [test_decrypt_columns](../conformance/test_crypto.py) | [test_encrypt_columns](../conformance/test_crypto.py) |
| `EncryptionAlgorithm.AES_GCM_CTR_V1` | union | [test_decrypt_columns](../conformance/test_crypto.py) | [test_encrypt_columns](../conformance/test_crypto.py) |
| `FileMetaData.version` | struct | [test_file_version](../conformance/test_wire.py) | [test_file_version](../conformance/test_wire.py) |
| `FileMetaData.row_groups` | struct | [test_generated_tables](../conformance/test_wire.py) | [test_generated_tables](../conformance/test_wire.py) |
| `PageHeader.crc` | struct | [test_checksum](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `ColumnMetaData.statistics` | struct | [test_footer_details](../conformance/test_metadata.py) | [test_write_indexes](../conformance/test_writer.py) |
| `ColumnMetaData.bloom_filter_offset` | struct | [test_bloom_location](../conformance/test_metadata.py) | [test_bloom_bitset](../conformance/test_metadata.py) |
| `ColumnChunk.column_index_offset` | struct | [test_footer_details](../conformance/test_metadata.py) | [test_write_indexes](../conformance/test_writer.py) |
| `ColumnChunk.offset_index_offset` | struct | [test_footer_details](../conformance/test_metadata.py) | [test_write_indexes](../conformance/test_writer.py) |
| `RowGroup.sorting_columns` | struct | [test_footer_details](../conformance/test_metadata.py) | [test_rewrite_ordering](../conformance/test_metadata.py) |
| `SchemaElement.field_id` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `FileMetaData.schema` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `FileMetaData.num_rows` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `SchemaElement.type` | struct | [schema only · test_dense_wire_fields](../conformance/test_idl.py) | [schema only · test_dense_wire_fields](../conformance/test_idl.py) |
| `SchemaElement.repetition_type` | struct | [schema only · test_dense_wire_fields](../conformance/test_idl.py) | [schema only · test_dense_wire_fields](../conformance/test_idl.py) |
| `SchemaElement.name` | struct | [schema only · test_dense_wire_fields](../conformance/test_idl.py) | [schema only · test_dense_wire_fields](../conformance/test_idl.py) |
| `SchemaElement.num_children` | struct | [schema only · test_dense_wire_fields](../conformance/test_idl.py) | [schema only · test_dense_wire_fields](../conformance/test_idl.py) |
| `RowGroup.columns` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `RowGroup.num_rows` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `RowGroup.total_byte_size` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `ColumnChunk.meta_data` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `ColumnMetaData.type` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `ColumnMetaData.path_in_schema` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `ColumnMetaData.codec` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `ColumnMetaData.num_values` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `ColumnMetaData.total_uncompressed_size` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `ColumnMetaData.total_compressed_size` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `ColumnMetaData.data_page_offset` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `PageHeader.type` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `PageHeader.uncompressed_page_size` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `PageHeader.compressed_page_size` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `PageHeader.data_page_header` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `DataPageHeader.num_values` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `DataPageHeader.encoding` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `DataPageHeader.definition_level_encoding` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `DataPageHeader.repetition_level_encoding` | struct | [test_dense_wire_fields](../conformance/test_idl.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `ColumnChunk.file_offset` | struct | [test_footer_properties](../conformance/test_details.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `ColumnMetaData.encodings` | struct | [test_footer_properties](../conformance/test_details.py) | [test_dense_wire_fields](../conformance/test_idl.py) |
| `PageHeader.dictionary_page_header` | struct | [test_dictionary_wire_fields](../conformance/test_idl.py) | [test_dictionary_wire_fields](../conformance/test_idl.py) |
| `DictionaryPageHeader.num_values` | struct | [test_dictionary_wire_fields](../conformance/test_idl.py) | [test_dictionary_wire_fields](../conformance/test_idl.py) |
| `DictionaryPageHeader.encoding` | struct | [test_dictionary_wire_fields](../conformance/test_idl.py) | [test_dictionary_wire_fields](../conformance/test_idl.py) |
| `ColumnMetaData.dictionary_page_offset` | struct | [test_dictionary_wire_fields](../conformance/test_idl.py) | [test_dictionary_wire_fields](../conformance/test_idl.py) |
| `DictionaryPageHeader.is_sorted` | struct | [test_dictionary_order](../conformance/test_idl.py) | [test_dictionary_order](../conformance/test_idl.py) |
| `PageHeader.data_page_header_v2` | struct | [test_v2_wire_fields](../conformance/test_idl.py) | [test_v2_wire_fields](../conformance/test_idl.py) |
| `DataPageHeaderV2.num_values` | struct | [test_v2_wire_fields](../conformance/test_idl.py) | [test_v2_wire_fields](../conformance/test_idl.py) |
| `DataPageHeaderV2.num_nulls` | struct | [test_v2_wire_fields](../conformance/test_idl.py) | [test_v2_wire_fields](../conformance/test_idl.py) |
| `DataPageHeaderV2.num_rows` | struct | [test_v2_wire_fields](../conformance/test_idl.py) | [test_v2_wire_fields](../conformance/test_idl.py) |
| `DataPageHeaderV2.encoding` | struct | [test_v2_wire_fields](../conformance/test_idl.py) | [test_v2_wire_fields](../conformance/test_idl.py) |
| `DataPageHeaderV2.definition_levels_byte_length` | struct | [test_v2_wire_fields](../conformance/test_idl.py) | [test_v2_wire_fields](../conformance/test_idl.py) |
| `DataPageHeaderV2.repetition_levels_byte_length` | struct | [test_v2_wire_fields](../conformance/test_idl.py) | [test_v2_wire_fields](../conformance/test_idl.py) |
| `DataPageHeaderV2.is_compressed` | struct | [test_v2_wire_fields](../conformance/test_idl.py) | [test_v2_wire_fields](../conformance/test_idl.py) |
| `DataPageHeader.statistics` | struct | [test_page_headers](../conformance/test_idl.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `DataPageHeaderV2.statistics` | struct | [test_page_headers](../conformance/test_idl.py) | [test_v2_properties](../conformance/test_properties.py) |
| `BoundaryOrder.UNORDERED` | enum | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `BoundaryOrder.ASCENDING` | enum | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `BoundaryOrder.DESCENDING` | enum | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `ColumnIndex.null_pages` | struct | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `ColumnIndex.min_values` | struct | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `ColumnIndex.max_values` | struct | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `ColumnIndex.boundary_order` | struct | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `ColumnIndex.null_counts` | struct | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `ColumnIndex.repetition_level_histograms` | struct | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `ColumnIndex.definition_level_histograms` | struct | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `PageLocation.offset` | struct | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `PageLocation.compressed_page_size` | struct | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `PageLocation.first_row_index` | struct | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `OffsetIndex.page_locations` | struct | [test_read_page_indexes](../conformance/test_page_index.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `ColumnIndex.nan_counts` | struct | [test_optional_index_fields](../conformance/test_page_index.py) | [test_apache_floating_orders](../conformance/test_bound_orders.py) |
| `OffsetIndex.unencoded_byte_array_data_bytes` | struct | [test_read_page_indexes](../conformance/test_page_index.py) | [test_physical_indexes](../conformance/test_page_index.py) |
| `ColumnChunk.file_path` | struct | [summary only · test_summary_files](../conformance/test_summary.py) | [summary only · test_summary_files](../conformance/test_summary.py) |
| `ColumnChunk.offset_index_length` | struct | [test_footer_details](../conformance/test_metadata.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `ColumnChunk.column_index_length` | struct | [test_footer_details](../conformance/test_metadata.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `RowGroup.file_offset` | struct | [test_footer_properties](../conformance/test_details.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `RowGroup.total_compressed_size` | struct | [test_footer_properties](../conformance/test_details.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `RowGroup.ordinal` | struct | [test_footer_properties](../conformance/test_details.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `PageEncodingStats.page_type` | struct | [test_footer_properties](../conformance/test_details.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `PageEncodingStats.encoding` | struct | [test_footer_properties](../conformance/test_details.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `PageEncodingStats.count` | struct | [test_footer_properties](../conformance/test_details.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `ColumnMetaData.encoding_stats` | struct | [test_footer_properties](../conformance/test_details.py) | [test_ordered_index_writer](../conformance/test_page_index.py) |
| `ColumnMetaData.size_statistics` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `SizeStatistics.unencoded_byte_array_data_bytes` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `SizeStatistics.repetition_level_histogram` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `SizeStatistics.definition_level_histogram` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `FileMetaData.key_value_metadata` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `FileMetaData.created_by` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `ColumnMetaData.key_value_metadata` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `KeyValue.key` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `KeyValue.value` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `Statistics.max` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `Statistics.min` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `Statistics.distinct_count` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `Statistics.nan_count` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `Statistics.is_max_value_exact` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `Statistics.is_min_value_exact` | struct | [test_footer_properties](../conformance/test_details.py) | [test_property_rewrite](../conformance/test_properties.py) |
| `Statistics.null_count` | struct | [test_footer_details](../conformance/test_metadata.py) | [test_write_indexes](../conformance/test_writer.py) |
| `Statistics.min_value` | struct | [test_footer_details](../conformance/test_metadata.py) | [test_write_indexes](../conformance/test_writer.py) |
| `Statistics.max_value` | struct | [test_footer_details](../conformance/test_metadata.py) | [test_write_indexes](../conformance/test_writer.py) |
| `SortingColumn.column_idx` | struct | [test_footer_details](../conformance/test_metadata.py) | [test_rewrite_ordering](../conformance/test_metadata.py) |
| `SortingColumn.descending` | struct | [test_footer_details](../conformance/test_metadata.py) | [test_rewrite_ordering](../conformance/test_metadata.py) |
| `SortingColumn.nulls_first` | struct | [test_footer_details](../conformance/test_metadata.py) | [test_rewrite_ordering](../conformance/test_metadata.py) |
| `FileMetaData.column_orders` | struct | [test_rewrite_ordering](../conformance/test_metadata.py) | [test_rewrite_ordering](../conformance/test_metadata.py) |
| `ColumnMetaData.geospatial_statistics` | struct | [test_geospatial_statistics](../conformance/test_details.py) | [test_geo_rewrite](../conformance/test_properties.py) |
| `GeospatialStatistics.bbox` | struct | [test_geospatial_statistics](../conformance/test_details.py) | [test_geo_rewrite](../conformance/test_properties.py) |
| `GeospatialStatistics.geospatial_types` | struct | [test_geospatial_statistics](../conformance/test_details.py) | [test_geo_rewrite](../conformance/test_properties.py) |
| `BoundingBox.xmin` | struct | [test_geospatial_statistics](../conformance/test_details.py) | [test_geo_rewrite](../conformance/test_properties.py) |
| `BoundingBox.xmax` | struct | [test_geospatial_statistics](../conformance/test_details.py) | [test_geo_rewrite](../conformance/test_properties.py) |
| `BoundingBox.ymin` | struct | [test_geospatial_statistics](../conformance/test_details.py) | [test_geo_rewrite](../conformance/test_properties.py) |
| `BoundingBox.ymax` | struct | [test_geospatial_statistics](../conformance/test_details.py) | [test_geo_rewrite](../conformance/test_properties.py) |
| `BoundingBox.zmin` | struct | [test_geospatial_statistics](../conformance/test_details.py) | [test_geo_rewrite](../conformance/test_properties.py) |
| `BoundingBox.zmax` | struct | [test_geospatial_statistics](../conformance/test_details.py) | [test_geo_rewrite](../conformance/test_properties.py) |
| `BoundingBox.mmin` | struct | [test_geospatial_statistics](../conformance/test_details.py) | [test_geo_rewrite](../conformance/test_properties.py) |
| `BoundingBox.mmax` | struct | [test_geospatial_statistics](../conformance/test_details.py) | [test_geo_rewrite](../conformance/test_properties.py) |
| `BloomFilterAlgorithm.BLOCK` | union | [test_bloom_group_pruning](../conformance/test_scan.py) | [test_bloom_group_pruning](../conformance/test_scan.py) |
| `BloomFilterHash.XXHASH` | union | [test_bloom_group_pruning](../conformance/test_scan.py) | [test_bloom_group_pruning](../conformance/test_scan.py) |
| `BloomFilterCompression.UNCOMPRESSED` | union | [test_bloom_group_pruning](../conformance/test_scan.py) | [test_bloom_group_pruning](../conformance/test_scan.py) |
| `BloomFilterHeader.numBytes` | struct | [test_bloom_group_pruning](../conformance/test_scan.py) | [test_bloom_group_pruning](../conformance/test_scan.py) |
| `BloomFilterHeader.algorithm` | struct | [test_bloom_group_pruning](../conformance/test_scan.py) | [test_bloom_group_pruning](../conformance/test_scan.py) |
| `BloomFilterHeader.hash` | struct | [test_bloom_group_pruning](../conformance/test_scan.py) | [test_bloom_group_pruning](../conformance/test_scan.py) |
| `BloomFilterHeader.compression` | struct | [test_bloom_group_pruning](../conformance/test_scan.py) | [test_bloom_group_pruning](../conformance/test_scan.py) |
| `ColumnMetaData.bloom_filter_length` | struct | [test_bloom_group_pruning](../conformance/test_scan.py) | [test_bloom_group_pruning](../conformance/test_scan.py) |
| `PageHeader.index_page_header` | struct | [test_skip_index_page](../conformance/test_wire.py) | [test_write_index_page](../conformance/test_wire.py) |
| `ColumnMetaData.index_page_offset` | struct | [test_write_index_page](../conformance/test_wire.py) | [test_write_index_page](../conformance/test_wire.py) |
| `SchemaElement.type_length` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `SchemaElement.converted_type` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `SchemaElement.scale` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `SchemaElement.precision` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `SchemaElement.logicalType` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `DecimalType.scale` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `DecimalType.precision` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `TimeUnit.MILLIS` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `TimeUnit.MICROS` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `TimeUnit.NANOS` | union | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `TimestampType.isAdjustedToUTC` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `TimestampType.unit` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `TimeType.isAdjustedToUTC` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `TimeType.unit` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `IntType.bitWidth` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `IntType.isSigned` | struct | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `VariantType.specification_version` | struct | [schema only · test_extended_annotations](../conformance/test_annotations.py) | [schema only · test_extended_annotations](../conformance/test_annotations.py) |
| `GeometryType.crs` | struct | [schema only · test_extended_annotations](../conformance/test_annotations.py) | [schema only · test_extended_annotations](../conformance/test_annotations.py) |
| `GeographyType.crs` | struct | [schema only · test_extended_annotations](../conformance/test_annotations.py) | [schema only · test_extended_annotations](../conformance/test_annotations.py) |
| `GeographyType.algorithm` | struct | [schema only · test_extended_annotations](../conformance/test_annotations.py) | [schema only · test_extended_annotations](../conformance/test_annotations.py) |
| `EdgeInterpolationAlgorithm.SPHERICAL` | enum | [schema only · test_extended_annotations](../conformance/test_annotations.py) | [schema only · test_extended_annotations](../conformance/test_annotations.py) |
| `EdgeInterpolationAlgorithm.VINCENTY` | enum | [schema only · test_extended_annotations](../conformance/test_annotations.py) | [schema only · test_extended_annotations](../conformance/test_annotations.py) |
| `EdgeInterpolationAlgorithm.THOMAS` | enum | [schema only · test_extended_annotations](../conformance/test_annotations.py) | [schema only · test_extended_annotations](../conformance/test_annotations.py) |
| `EdgeInterpolationAlgorithm.ANDOYER` | enum | [schema only · test_extended_annotations](../conformance/test_annotations.py) | [schema only · test_extended_annotations](../conformance/test_annotations.py) |
| `EdgeInterpolationAlgorithm.KARNEY` | enum | [schema only · test_extended_annotations](../conformance/test_annotations.py) | [schema only · test_extended_annotations](../conformance/test_annotations.py) |
| `EncryptionWithColumnKey.path_in_schema` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `EncryptionWithColumnKey.key_metadata` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `ColumnCryptoMetaData.ENCRYPTION_WITH_FOOTER_KEY` | union | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `ColumnCryptoMetaData.ENCRYPTION_WITH_COLUMN_KEY` | union | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `ColumnChunk.crypto_metadata` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `ColumnChunk.encrypted_column_metadata` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `AesGcmV1.aad_prefix` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `AesGcmV1.aad_file_unique` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `AesGcmV1.supply_aad_prefix` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `AesGcmCtrV1.aad_prefix` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `AesGcmCtrV1.aad_file_unique` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `AesGcmCtrV1.supply_aad_prefix` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `FileMetaData.encryption_algorithm` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `FileMetaData.footer_signing_key_metadata` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `FileCryptoMetaData.encryption_algorithm` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
| `FileCryptoMetaData.key_metadata` | struct | [test_crypto_metadata](../conformance/test_crypto.py) | [test_crypto_metadata](../conformance/test_crypto.py) |
