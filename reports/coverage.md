# Feature evidence

Reference [parquet-format 2.14.0](https://github.com/apache/parquet-format/blob/04d56f291ff963e98bc37ab8100e2fc133ff583c/src/main/thrift/parquet.thrift).
87 read and 87 write entries have passing examples
among 87 tracked items. Each link covers the **tested subset** only.
A dash means no positive claim. Counts include legacy features and do not
measure a percentage of the full standard. See [scope](../README.md).

The catalog expands the Thrift enums and unions selected in
[features.toml](../conformance/features.toml) plus explicit metadata fields.
RLE examples include hybrid repetition and definition levels. Deprecated V1
BIT_PACKED writes are checked against parquet-java. PyArrow 23 returns different
values for the nested legacy fixture. Annotation links
cover schema parsing, physical-type checks and preservation during rewrite.
They do not establish logical value conversion, validation of individual
values, all container layouts, or all combinations.
INDEX_PAGE evidence covers an opaque envelope, root offset and CRC. Thrift
leaves its payload unspecified. It does not establish page index lookup.
Encryption entries exercise encrypted V1 pages. [Additional tests](../conformance/test_crypto.py)
cover signed footers and PyArrow V2. Encrypted auxiliary indexes and Bloom
filters are omitted. See [provider requirements and limits](../README.md#modular-encryption).
Physical rewrites preserve known column order tags and single-group sorting
keys. They drop sorting keys when merging groups. Reader checks for page indexes cover
locations and bounds. The V2 integer writer test verifies page bounds, counts and
offsets with arrow-rs. Split-block Bloom filters are checked against Apache bytes
and arrow-rs membership queries. Neither direction tests pruning or ordering comparisons.

| Item | Reader evidence | Writer evidence |
|---|---|---|
| `Type.BOOLEAN` | [test_physical_types](../conformance/test_physical.py) | [test_physical_types](../conformance/test_physical.py) |
| `Type.INT32` | [test_apache_int32_checksums](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `Type.INT64` | [test_five_engines](../conformance/test_matrix.py) | [test_five_engines](../conformance/test_matrix.py) |
| `Type.INT96` | [test_physical_types](../conformance/test_physical.py) | [test_physical_types](../conformance/test_physical.py) |
| `Type.FLOAT` | [test_physical_types](../conformance/test_physical.py) | [test_physical_types](../conformance/test_physical.py) |
| `Type.DOUBLE` | [test_physical_types](../conformance/test_physical.py) | [test_physical_types](../conformance/test_physical.py) |
| `Type.BYTE_ARRAY` | [test_physical_types](../conformance/test_physical.py) | [test_physical_types](../conformance/test_physical.py) |
| `Type.FIXED_LEN_BYTE_ARRAY` | [test_physical_types](../conformance/test_physical.py) | [test_physical_types](../conformance/test_physical.py) |
| `FieldRepetitionType.REQUIRED` | [test_empty_pages](../conformance/test_pages.py) | [test_five_engines](../conformance/test_matrix.py) |
| `FieldRepetitionType.OPTIONAL` | [test_null_page](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `FieldRepetitionType.REPEATED` | [test_nested](../conformance/test_physical.py) | [test_nested](../conformance/test_physical.py) |
| `LogicalType.STRING` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.MAP` | [schema only · test_nested](../conformance/test_physical.py) | [schema only · test_nested](../conformance/test_physical.py) |
| `LogicalType.LIST` | [schema only · test_nested](../conformance/test_physical.py) | [schema only · test_nested](../conformance/test_physical.py) |
| `LogicalType.ENUM` | [schema only · test_legacy_labels](../conformance/test_annotations.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `LogicalType.DECIMAL` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.DATE` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.TIME` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.TIMESTAMP` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.INTEGER` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.UNKNOWN` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.JSON` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.BSON` | [schema only · test_physical_fixtures](../conformance/test_physical.py) | [schema only · test_physical_fixtures](../conformance/test_physical.py) |
| `LogicalType.UUID` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.FLOAT16` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `LogicalType.VARIANT` | [schema only · test_physical_fixtures](../conformance/test_physical.py) | [schema only · test_physical_fixtures](../conformance/test_physical.py) |
| `LogicalType.GEOMETRY` | [schema only · test_physical_fixtures](../conformance/test_physical.py) | [schema only · test_physical_fixtures](../conformance/test_physical.py) |
| `LogicalType.GEOGRAPHY` | [schema only · test_physical_fixtures](../conformance/test_physical.py) | [schema only · test_physical_fixtures](../conformance/test_physical.py) |
| `LogicalType.FILE` | [schema only · test_file_groups](../conformance/test_annotations.py) | [schema only · test_file_groups](../conformance/test_annotations.py) |
| `ConvertedType.UTF8` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.MAP` | [schema only · test_legacy_groups](../conformance/test_annotations.py) | [schema only · test_legacy_groups](../conformance/test_annotations.py) |
| `ConvertedType.MAP_KEY_VALUE` | [schema only · test_legacy_groups](../conformance/test_annotations.py) | [schema only · test_legacy_groups](../conformance/test_annotations.py) |
| `ConvertedType.LIST` | [schema only · test_legacy_groups](../conformance/test_annotations.py) | [schema only · test_legacy_groups](../conformance/test_annotations.py) |
| `ConvertedType.ENUM` | [schema only · test_legacy_labels](../conformance/test_annotations.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `ConvertedType.DECIMAL` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.DATE` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.TIME_MILLIS` | [schema only · test_legacy_labels](../conformance/test_annotations.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `ConvertedType.TIME_MICROS` | [schema only · test_legacy_labels](../conformance/test_annotations.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `ConvertedType.TIMESTAMP_MILLIS` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.TIMESTAMP_MICROS` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.UINT_8` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.UINT_16` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.UINT_32` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.UINT_64` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.INT_8` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.INT_16` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.INT_32` | [schema only · test_legacy_labels](../conformance/test_annotations.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `ConvertedType.INT_64` | [schema only · test_five_engines](../conformance/test_matrix.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `ConvertedType.JSON` | [schema only · test_schema_annotations](../conformance/test_annotations.py) | [schema only · test_schema_annotations](../conformance/test_annotations.py) |
| `ConvertedType.BSON` | [schema only · test_physical_fixtures](../conformance/test_physical.py) | [schema only · test_physical_fixtures](../conformance/test_physical.py) |
| `ConvertedType.INTERVAL` | [schema only · test_legacy_labels](../conformance/test_annotations.py) | [schema only · test_legacy_labels](../conformance/test_annotations.py) |
| `Encoding.PLAIN` | [test_five_engines](../conformance/test_matrix.py) | [test_five_engines](../conformance/test_matrix.py) |
| `Encoding.PLAIN_DICTIONARY` | [test_legacy_dictionary](../conformance/test_encodings.py) | [test_legacy_writes](../conformance/test_physical.py) |
| `Encoding.RLE` | [test_nullable_round_trips](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `Encoding.BIT_PACKED` | [test_packed_levels](../conformance/test_wire.py) | [test_legacy_writes](../conformance/test_physical.py) |
| `Encoding.DELTA_BINARY_PACKED` | [test_delta_binary_packed](../conformance/test_encodings.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.DELTA_LENGTH_BYTE_ARRAY` | [test_delta_bytes](../conformance/test_physical.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.DELTA_BYTE_ARRAY` | [test_delta_bytes](../conformance/test_physical.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.RLE_DICTIONARY` | [test_dictionary](../conformance/test_encodings.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.BYTE_STREAM_SPLIT` | [test_byte_stream_split](../conformance/test_encodings.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.ALP` | [test_apache_alp](../conformance/test_physical.py) | [test_write_alp](../conformance/test_alp.py) |
| `CompressionCodec.UNCOMPRESSED` | [test_five_engines](../conformance/test_matrix.py) | [test_five_engines](../conformance/test_matrix.py) |
| `CompressionCodec.SNAPPY` | [test_apache_snappy](../conformance/test_encodings.py) | [test_write_compressed](../conformance/test_writer.py) |
| `CompressionCodec.GZIP` | [test_gzip](../conformance/test_encodings.py) | [test_write_compressed](../conformance/test_writer.py) |
| `CompressionCodec.LZO` | [test_lzo_read](../conformance/test_lzo.py) | [test_lzo_write](../conformance/test_lzo.py) |
| `CompressionCodec.BROTLI` | [test_brotli](../conformance/test_encodings.py) | [test_write_compressed](../conformance/test_writer.py) |
| `CompressionCodec.LZ4` | [test_physical_fixtures](../conformance/test_physical.py) | [test_legacy_lz4_write](../conformance/test_writer.py) |
| `CompressionCodec.ZSTD` | [test_zstd](../conformance/test_encodings.py) | [test_write_compressed](../conformance/test_writer.py) |
| `CompressionCodec.LZ4_RAW` | [test_block_codecs](../conformance/test_encodings.py) | [test_write_compressed](../conformance/test_writer.py) |
| `PageType.DATA_PAGE` | [test_empty_pages](../conformance/test_pages.py) | [test_five_engines](../conformance/test_matrix.py) |
| `PageType.INDEX_PAGE` | [test_skip_index_page](../conformance/test_wire.py) | [test_write_index_page](../conformance/test_wire.py) |
| `PageType.DICTIONARY_PAGE` | [test_dictionary](../conformance/test_encodings.py) | [test_write_encodings](../conformance/test_physical.py) |
| `PageType.DATA_PAGE_V2` | [test_empty_pages](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `ColumnOrder.TYPE_ORDER` | [test_footer_details](../conformance/test_metadata.py) | [test_write_indexes](../conformance/test_writer.py) |
| `ColumnOrder.IEEE_754_TOTAL_ORDER` | [test_column_orders](../conformance/test_metadata.py) | [test_rewrite_ordering](../conformance/test_metadata.py) |
| `ColumnOrder.INT96_TIMESTAMP_ORDER` | [test_column_orders](../conformance/test_metadata.py) | [test_rewrite_ordering](../conformance/test_metadata.py) |
| `EncryptionAlgorithm.AES_GCM_V1` | [test_decrypt_columns](../conformance/test_crypto.py) | [test_encrypt_columns](../conformance/test_crypto.py) |
| `EncryptionAlgorithm.AES_GCM_CTR_V1` | [test_decrypt_columns](../conformance/test_crypto.py) | [test_encrypt_columns](../conformance/test_crypto.py) |
| `FileMetaData.version` | [test_file_version](../conformance/test_wire.py) | [test_file_version](../conformance/test_wire.py) |
| `FileMetaData.row_groups` | [test_generated_tables](../conformance/test_wire.py) | [test_generated_tables](../conformance/test_wire.py) |
| `PageHeader.crc` | [test_checksum](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `ColumnMetaData.statistics` | [test_footer_details](../conformance/test_metadata.py) | [test_write_indexes](../conformance/test_writer.py) |
| `ColumnMetaData.bloom_filter_offset` | [test_bloom_location](../conformance/test_metadata.py) | [test_bloom_bitset](../conformance/test_metadata.py) |
| `ColumnChunk.column_index_offset` | [test_footer_details](../conformance/test_metadata.py) | [test_write_indexes](../conformance/test_writer.py) |
| `ColumnChunk.offset_index_offset` | [test_footer_details](../conformance/test_metadata.py) | [test_write_indexes](../conformance/test_writer.py) |
| `RowGroup.sorting_columns` | [test_footer_details](../conformance/test_metadata.py) | [test_rewrite_ordering](../conformance/test_metadata.py) |
| `SchemaElement.field_id` | [test_schema_annotations](../conformance/test_annotations.py) | [test_schema_annotations](../conformance/test_annotations.py) |
