# Feature evidence

Reference [parquet-format 2.14.0](https://github.com/apache/parquet-format/blob/04d56f291ff963e98bc37ab8100e2fc133ff583c/src/main/thrift/parquet.thrift).
31 read and 27 write entries have passing examples
among 87 tracked items. Each link covers the **tested subset** only.
A dash means no positive claim. Counts include legacy features and do not
measure a percentage of the full standard. See [scope](../README.md).

The catalog expands the Thrift enums and unions selected in
[features.toml](../conformance/features.toml) plus explicit metadata fields.
RLE examples include hybrid repetition and definition levels. Integer annotations cover the tested
signed legacy representation. No claim is made for all combinations.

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
| `LogicalType.STRING` | — | — |
| `LogicalType.MAP` | — | — |
| `LogicalType.LIST` | — | — |
| `LogicalType.ENUM` | — | — |
| `LogicalType.DECIMAL` | — | — |
| `LogicalType.DATE` | — | — |
| `LogicalType.TIME` | — | — |
| `LogicalType.TIMESTAMP` | — | — |
| `LogicalType.INTEGER` | — | — |
| `LogicalType.UNKNOWN` | — | — |
| `LogicalType.JSON` | — | — |
| `LogicalType.BSON` | — | — |
| `LogicalType.UUID` | — | — |
| `LogicalType.FLOAT16` | — | — |
| `LogicalType.VARIANT` | — | — |
| `LogicalType.GEOMETRY` | — | — |
| `LogicalType.GEOGRAPHY` | — | — |
| `LogicalType.FILE` | — | — |
| `ConvertedType.UTF8` | — | — |
| `ConvertedType.MAP` | — | — |
| `ConvertedType.MAP_KEY_VALUE` | — | — |
| `ConvertedType.LIST` | — | — |
| `ConvertedType.ENUM` | — | — |
| `ConvertedType.DECIMAL` | — | — |
| `ConvertedType.DATE` | — | — |
| `ConvertedType.TIME_MILLIS` | — | — |
| `ConvertedType.TIME_MICROS` | — | — |
| `ConvertedType.TIMESTAMP_MILLIS` | — | — |
| `ConvertedType.TIMESTAMP_MICROS` | — | — |
| `ConvertedType.UINT_8` | — | — |
| `ConvertedType.UINT_16` | — | — |
| `ConvertedType.UINT_32` | — | — |
| `ConvertedType.UINT_64` | — | — |
| `ConvertedType.INT_8` | — | — |
| `ConvertedType.INT_16` | — | — |
| `ConvertedType.INT_32` | — | — |
| `ConvertedType.INT_64` | [test_five_engines](../conformance/test_matrix.py) | — |
| `ConvertedType.JSON` | — | — |
| `ConvertedType.BSON` | — | — |
| `ConvertedType.INTERVAL` | — | — |
| `Encoding.PLAIN` | [test_five_engines](../conformance/test_matrix.py) | [test_five_engines](../conformance/test_matrix.py) |
| `Encoding.PLAIN_DICTIONARY` | [test_legacy_dictionary](../conformance/test_encodings.py) | — |
| `Encoding.RLE` | [test_nullable_round_trips](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `Encoding.BIT_PACKED` | — | — |
| `Encoding.DELTA_BINARY_PACKED` | [test_delta_binary_packed](../conformance/test_encodings.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.DELTA_LENGTH_BYTE_ARRAY` | [test_delta_bytes](../conformance/test_physical.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.DELTA_BYTE_ARRAY` | [test_delta_bytes](../conformance/test_physical.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.RLE_DICTIONARY` | [test_dictionary](../conformance/test_encodings.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.BYTE_STREAM_SPLIT` | [test_byte_stream_split](../conformance/test_encodings.py) | [test_write_encodings](../conformance/test_physical.py) |
| `Encoding.ALP` | — | — |
| `CompressionCodec.UNCOMPRESSED` | [test_five_engines](../conformance/test_matrix.py) | [test_five_engines](../conformance/test_matrix.py) |
| `CompressionCodec.SNAPPY` | [test_apache_snappy](../conformance/test_encodings.py) | [test_write_compressed](../conformance/test_writer.py) |
| `CompressionCodec.GZIP` | [test_gzip](../conformance/test_encodings.py) | — |
| `CompressionCodec.LZO` | — | — |
| `CompressionCodec.BROTLI` | — | — |
| `CompressionCodec.LZ4` | [test_physical_fixtures](../conformance/test_physical.py) | — |
| `CompressionCodec.ZSTD` | — | — |
| `CompressionCodec.LZ4_RAW` | [test_block_codecs](../conformance/test_encodings.py) | [test_write_compressed](../conformance/test_writer.py) |
| `PageType.DATA_PAGE` | [test_empty_pages](../conformance/test_pages.py) | [test_five_engines](../conformance/test_matrix.py) |
| `PageType.INDEX_PAGE` | — | — |
| `PageType.DICTIONARY_PAGE` | [test_dictionary](../conformance/test_encodings.py) | [test_write_encodings](../conformance/test_physical.py) |
| `PageType.DATA_PAGE_V2` | [test_empty_pages](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `ColumnOrder.TYPE_ORDER` | — | — |
| `ColumnOrder.IEEE_754_TOTAL_ORDER` | — | — |
| `ColumnOrder.INT96_TIMESTAMP_ORDER` | — | — |
| `EncryptionAlgorithm.AES_GCM_V1` | — | — |
| `EncryptionAlgorithm.AES_GCM_CTR_V1` | — | — |
| `FileMetaData.version` | [test_file_version](../conformance/test_wire.py) | [test_file_version](../conformance/test_wire.py) |
| `FileMetaData.row_groups` | [test_generated_tables](../conformance/test_wire.py) | [test_generated_tables](../conformance/test_wire.py) |
| `PageHeader.crc` | [test_checksum](../conformance/test_pages.py) | [test_write_table](../conformance/test_writer.py) |
| `ColumnMetaData.statistics` | — | — |
| `ColumnMetaData.bloom_filter_offset` | — | — |
| `ColumnChunk.column_index_offset` | — | — |
| `ColumnChunk.offset_index_offset` | — | — |
| `RowGroup.sorting_columns` | — | — |
| `SchemaElement.field_id` | — | — |
