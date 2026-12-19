# Feature evidence

Reference [parquet-format 2.14.0](https://github.com/apache/parquet-format/blob/04d56f291ff963e98bc37ab8100e2fc133ff583c/src/main/thrift/parquet.thrift).
The inventory includes every member of 69 Thrift declarations.
Of 239 enum values, union arms and struct fields, 87 have linked read tests
and 87 have linked write tests. Each link covers the **tested subset** only.
An empty marker struct contributes no fields. Counts include legacy features and
do not measure a percentage of the full standard. See [scope](../README.md).

The first 87 rows come from the groups and fields selected in
[features.toml](../conformance/features.toml). Remaining members follow in
declaration order. A dash means no direct test mapping. Tests may exercise
those fields indirectly. The inventory includes no behavioral rules from prose.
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
| `ColumnOrder.IEEE_754_TOTAL_ORDER` | union | [test_column_orders](../conformance/test_metadata.py) | [test_rewrite_ordering](../conformance/test_metadata.py) |
| `ColumnOrder.INT96_TIMESTAMP_ORDER` | union | [test_column_orders](../conformance/test_metadata.py) | [test_rewrite_ordering](../conformance/test_metadata.py) |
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
| `SchemaElement.field_id` | struct | [test_schema_annotations](../conformance/test_annotations.py) | [test_schema_annotations](../conformance/test_annotations.py) |
| `SizeStatistics.unencoded_byte_array_data_bytes` | struct | — | — |
| `SizeStatistics.repetition_level_histogram` | struct | — | — |
| `SizeStatistics.definition_level_histogram` | struct | — | — |
| `BoundingBox.xmin` | struct | — | — |
| `BoundingBox.xmax` | struct | — | — |
| `BoundingBox.ymin` | struct | — | — |
| `BoundingBox.ymax` | struct | — | — |
| `BoundingBox.zmin` | struct | — | — |
| `BoundingBox.zmax` | struct | — | — |
| `BoundingBox.mmin` | struct | — | — |
| `BoundingBox.mmax` | struct | — | — |
| `GeospatialStatistics.bbox` | struct | — | — |
| `GeospatialStatistics.geospatial_types` | struct | — | — |
| `Statistics.max` | struct | — | — |
| `Statistics.min` | struct | — | — |
| `Statistics.null_count` | struct | — | — |
| `Statistics.distinct_count` | struct | — | — |
| `Statistics.max_value` | struct | — | — |
| `Statistics.min_value` | struct | — | — |
| `Statistics.is_max_value_exact` | struct | — | — |
| `Statistics.is_min_value_exact` | struct | — | — |
| `Statistics.nan_count` | struct | — | — |
| `DecimalType.scale` | struct | — | — |
| `DecimalType.precision` | struct | — | — |
| `TimeUnit.MILLIS` | union | — | — |
| `TimeUnit.MICROS` | union | — | — |
| `TimeUnit.NANOS` | union | — | — |
| `TimestampType.isAdjustedToUTC` | struct | — | — |
| `TimestampType.unit` | struct | — | — |
| `TimeType.isAdjustedToUTC` | struct | — | — |
| `TimeType.unit` | struct | — | — |
| `IntType.bitWidth` | struct | — | — |
| `IntType.isSigned` | struct | — | — |
| `VariantType.specification_version` | struct | — | — |
| `EdgeInterpolationAlgorithm.SPHERICAL` | enum | — | — |
| `EdgeInterpolationAlgorithm.VINCENTY` | enum | — | — |
| `EdgeInterpolationAlgorithm.THOMAS` | enum | — | — |
| `EdgeInterpolationAlgorithm.ANDOYER` | enum | — | — |
| `EdgeInterpolationAlgorithm.KARNEY` | enum | — | — |
| `GeometryType.crs` | struct | — | — |
| `GeographyType.crs` | struct | — | — |
| `GeographyType.algorithm` | struct | — | — |
| `SchemaElement.type` | struct | — | — |
| `SchemaElement.type_length` | struct | — | — |
| `SchemaElement.repetition_type` | struct | — | — |
| `SchemaElement.name` | struct | — | — |
| `SchemaElement.num_children` | struct | — | — |
| `SchemaElement.converted_type` | struct | — | — |
| `SchemaElement.scale` | struct | — | — |
| `SchemaElement.precision` | struct | — | — |
| `SchemaElement.logicalType` | struct | — | — |
| `BoundaryOrder.UNORDERED` | enum | — | — |
| `BoundaryOrder.ASCENDING` | enum | — | — |
| `BoundaryOrder.DESCENDING` | enum | — | — |
| `DataPageHeader.num_values` | struct | — | — |
| `DataPageHeader.encoding` | struct | — | — |
| `DataPageHeader.definition_level_encoding` | struct | — | — |
| `DataPageHeader.repetition_level_encoding` | struct | — | — |
| `DataPageHeader.statistics` | struct | — | — |
| `DictionaryPageHeader.num_values` | struct | — | — |
| `DictionaryPageHeader.encoding` | struct | — | — |
| `DictionaryPageHeader.is_sorted` | struct | — | — |
| `DataPageHeaderV2.num_values` | struct | — | — |
| `DataPageHeaderV2.num_nulls` | struct | — | — |
| `DataPageHeaderV2.num_rows` | struct | — | — |
| `DataPageHeaderV2.encoding` | struct | — | — |
| `DataPageHeaderV2.definition_levels_byte_length` | struct | — | — |
| `DataPageHeaderV2.repetition_levels_byte_length` | struct | — | — |
| `DataPageHeaderV2.is_compressed` | struct | — | — |
| `DataPageHeaderV2.statistics` | struct | — | — |
| `BloomFilterAlgorithm.BLOCK` | union | — | — |
| `BloomFilterHash.XXHASH` | union | — | — |
| `BloomFilterCompression.UNCOMPRESSED` | union | — | — |
| `BloomFilterHeader.numBytes` | struct | — | — |
| `BloomFilterHeader.algorithm` | struct | — | — |
| `BloomFilterHeader.hash` | struct | — | — |
| `BloomFilterHeader.compression` | struct | — | — |
| `PageHeader.type` | struct | — | — |
| `PageHeader.uncompressed_page_size` | struct | — | — |
| `PageHeader.compressed_page_size` | struct | — | — |
| `PageHeader.data_page_header` | struct | — | — |
| `PageHeader.index_page_header` | struct | — | — |
| `PageHeader.dictionary_page_header` | struct | — | — |
| `PageHeader.data_page_header_v2` | struct | — | — |
| `KeyValue.key` | struct | — | — |
| `KeyValue.value` | struct | — | — |
| `SortingColumn.column_idx` | struct | — | — |
| `SortingColumn.descending` | struct | — | — |
| `SortingColumn.nulls_first` | struct | — | — |
| `PageEncodingStats.page_type` | struct | — | — |
| `PageEncodingStats.encoding` | struct | — | — |
| `PageEncodingStats.count` | struct | — | — |
| `ColumnMetaData.type` | struct | — | — |
| `ColumnMetaData.encodings` | struct | — | — |
| `ColumnMetaData.path_in_schema` | struct | — | — |
| `ColumnMetaData.codec` | struct | — | — |
| `ColumnMetaData.num_values` | struct | — | — |
| `ColumnMetaData.total_uncompressed_size` | struct | — | — |
| `ColumnMetaData.total_compressed_size` | struct | — | — |
| `ColumnMetaData.key_value_metadata` | struct | — | — |
| `ColumnMetaData.data_page_offset` | struct | — | — |
| `ColumnMetaData.index_page_offset` | struct | — | — |
| `ColumnMetaData.dictionary_page_offset` | struct | — | — |
| `ColumnMetaData.encoding_stats` | struct | — | — |
| `ColumnMetaData.bloom_filter_length` | struct | — | — |
| `ColumnMetaData.size_statistics` | struct | — | — |
| `ColumnMetaData.geospatial_statistics` | struct | — | — |
| `EncryptionWithColumnKey.path_in_schema` | struct | — | — |
| `EncryptionWithColumnKey.key_metadata` | struct | — | — |
| `ColumnCryptoMetaData.ENCRYPTION_WITH_FOOTER_KEY` | union | — | — |
| `ColumnCryptoMetaData.ENCRYPTION_WITH_COLUMN_KEY` | union | — | — |
| `ColumnChunk.file_path` | struct | — | — |
| `ColumnChunk.file_offset` | struct | — | — |
| `ColumnChunk.meta_data` | struct | — | — |
| `ColumnChunk.offset_index_length` | struct | — | — |
| `ColumnChunk.column_index_length` | struct | — | — |
| `ColumnChunk.crypto_metadata` | struct | — | — |
| `ColumnChunk.encrypted_column_metadata` | struct | — | — |
| `RowGroup.columns` | struct | — | — |
| `RowGroup.total_byte_size` | struct | — | — |
| `RowGroup.num_rows` | struct | — | — |
| `RowGroup.file_offset` | struct | — | — |
| `RowGroup.total_compressed_size` | struct | — | — |
| `RowGroup.ordinal` | struct | — | — |
| `PageLocation.offset` | struct | — | — |
| `PageLocation.compressed_page_size` | struct | — | — |
| `PageLocation.first_row_index` | struct | — | — |
| `OffsetIndex.page_locations` | struct | — | — |
| `OffsetIndex.unencoded_byte_array_data_bytes` | struct | — | — |
| `ColumnIndex.null_pages` | struct | — | — |
| `ColumnIndex.min_values` | struct | — | — |
| `ColumnIndex.max_values` | struct | — | — |
| `ColumnIndex.boundary_order` | struct | — | — |
| `ColumnIndex.null_counts` | struct | — | — |
| `ColumnIndex.repetition_level_histograms` | struct | — | — |
| `ColumnIndex.definition_level_histograms` | struct | — | — |
| `ColumnIndex.nan_counts` | struct | — | — |
| `AesGcmV1.aad_prefix` | struct | — | — |
| `AesGcmV1.aad_file_unique` | struct | — | — |
| `AesGcmV1.supply_aad_prefix` | struct | — | — |
| `AesGcmCtrV1.aad_prefix` | struct | — | — |
| `AesGcmCtrV1.aad_file_unique` | struct | — | — |
| `AesGcmCtrV1.supply_aad_prefix` | struct | — | — |
| `FileMetaData.schema` | struct | — | — |
| `FileMetaData.num_rows` | struct | — | — |
| `FileMetaData.key_value_metadata` | struct | — | — |
| `FileMetaData.created_by` | struct | — | — |
| `FileMetaData.column_orders` | struct | — | — |
| `FileMetaData.encryption_algorithm` | struct | — | — |
| `FileMetaData.footer_signing_key_metadata` | struct | — | — |
| `FileCryptoMetaData.encryption_algorithm` | struct | — | — |
| `FileCryptoMetaData.key_metadata` | struct | — | — |
