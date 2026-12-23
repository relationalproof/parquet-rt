# parquet-rt

[![Portable conformance](https://github.com/relationalproof/parquet-rt/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/relationalproof/parquet-rt/actions/workflows/ci.yml)
[![Portable line coverage gate](https://img.shields.io/badge/portable%20line%20gate-%E2%89%A595%25-287444)](conformance/lines.py)
[![Rattle](https://img.shields.io/badge/Rattle-3237c1496-5845a0)](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
[![Parquet specification reference](https://img.shields.io/badge/Parquet%20spec-2.14.0-006b8f)](reports/coverage.md)
[![arrow-rs benchmark](https://img.shields.io/badge/arrow--rs-60.2.0-orange)](reports/allocators.md)

An experimental, in-memory Apache Parquet library written in [Rattle](https://github.com/anthropics/rattle) for x86-64 Linux. It provides a typed integer API and a physical column API for inspecting and rewriting nested files. The project tracks interoperability, executable line coverage, and checked contracts separately.

[繁體中文](README.zh-TW.md) · [Requirement inventory](reports/requirements.md) · [Feature evidence](reports/coverage.md) · [Format behaviors](reports/behavior.md) · [Compatibility](reports/compatibility.md) · [Proofs](reports/verification.md) · [Benchmarks](reports/allocators.md)

## Supported files

| Capability | Read | Write |
|---|---|---|
| Dense integer API | Flat INT32 widened to i64 and INT64 | Required INT64, V1 |
| Compact `FlatI64` | One or more signed INT64 leaves, required or optional | V1 PLAIN or dictionary with optional Snappy. V2 adds delta, byte stream split, optional CRCs, indexes, Bloom filters and all supported codecs |
| Compact `ListI64` | Required, optional and legacy lists of signed INT64 | Three-level optional LIST and elements, V1 or V2, optional V2 indexes and Bloom filters, PLAIN, dictionary, delta or byte stream split |
| Nullable integer API | Flat INT32 and INT64 | INT32 and INT64, V2 with page CRCs, statistics and page indexes |
| Variant | Reassemble V1 scalars, arrays and partially shredded objects under repeated or non-repeated parents | One optional VARIANT(1) column, optionally nested inside LISTs |
| Physical API | All eight physical types, including nested columns | V1 or V2 with selectable encoding. V2 adds compression and optional CRCs |
| File metadata version | 1 and 2 | 1 |
| Data pages | V1 and V2, empty pages, optional CRC32, skip opaque INDEX_PAGE | V1 and V2, opaque INDEX_PAGE with CRC32 |
| Modular encryption | Provider-backed AES_GCM_V1 and AES_GCM_CTR_V1, encrypted or signed footer | Same modes, uniform or per-column keys |
| Encoding | PLAIN, hybrid and legacy BIT_PACKED levels, dictionary, delta integers and byte arrays, byte stream split, ALP | PLAIN, hybrid and legacy BIT_PACKED levels, dictionary, delta integers and byte arrays, byte stream split, ALP |
| Compression | Uncompressed, Snappy, LZ4_RAW, legacy LZ4, raw LZO1X, Brotli, GZIP and dictionary-free ZSTD | Uncompressed, Snappy, raw LZO1X, Brotli, GZIP, ZSTD, LZ4_RAW and legacy Hadoop LZ4 on V2 physical and integer columns |

Use trusted test data. The reader expects increasing Thrift field IDs and non-overlapping in-file chunks in schema order. Limits include 67,108,864 table cells, 512 MiB per decoded page by default and 32 levels of schema nesting. The typed API accepts unannotated integers and matching legacy signed annotations. The physical API parses common logical annotations, checks physical-type compatibility and preserves the serialized schema. Each leaf exposes annotations along its path. Physical rewrites retain known column order tags and single-group sorting keys. Merging groups drops their local sorting keys. FILE groups are checked for field names, types and optionality. The reader does not fetch referenced files or validate their contents. Use the separate Variant API below to reassemble shredded data. General logical type conversion remains open. General predicate evaluation and full format validation remain open.

`FlatI64` holds a name, compact non-null `values` and optional `definitions` (one i16 per row, 0 for null and 1 for present). `batch.read(file)` reuses both buffers. `batch.write(&mut out, group_rows, page_rows, encoding, codec)` reuses the output vector and omits value statistics, indexes and page CRCs. Dictionary mode keeps complete dictionary-encoded pages until a new key exceeds 65,536 entries or the probe limit. The affected page and all later pages in that chunk use PLAIN. If no complete page contains a key before fallback, the writer omits the dictionary. All-null chunks also use PLAIN. Required V1 PLAIN Snappy pages can use one literal when sampled words appear diverse. This saves match searches but can miss compression opportunities. Discard partial outputs on error.

For V2, call `batch.write_v2` with the same arguments. It checksums dictionary and data pages. Use `batch.write_v2_without_crc` to omit those checksums. Both accept `Encoding::Plain`, `Dictionary`, `Delta` and `ByteStreamSplit` and omit value statistics and indexes. Definition levels stay uncompressed. Each data page stores compressed values only if they shrink. For Snappy, the writer samples encoded values outside dictionary mode and may skip a compression opportunity. The [compact column tests](conformance/test_flat.py) cross-check PyArrow and typed arrow-rs. LZO and legacy LZ4 have same-library round trips only for this API.

Use `batch.write_v2_indexed(&mut out, group_rows, page_rows, encoding, codec, crc)` on a `FlatI64` to add chunk statistics, level histograms, ColumnIndex and OffsetIndex. For multiple columns, use `write_flat_i64_v2_indexed(&columns, &mut out, group_rows, page_rows, encoding, codec, crc)`. The writer recomputes signed bounds per page and per column chunk and omits extrema on all-null pages. Each column has its own dictionary and dense value cursor. The last argument controls checksums for dictionary and data pages.

For a `ListI64`, `batch.read(file)` reuses three vectors. It normalizes required and optional three-level lists, two-level lists of repeated primitives and standalone repeated INT64 to the same nullable layout. Legacy repeated groups named `array` or `<parent>_tuple` describe struct elements and are rejected by this integer API. Each position carries i16 repetition and definition levels. Repetition 0 starts a list and 1 continues it. Definitions 0 through 3 mean null list, empty list, null element and present element. Only present elements consume an i64 in `values`. For example, `[null, [], [null, 7]]` uses repetitions `[0, 0, 0, 1]`, definitions `[0, 1, 2, 3]` and values `[7]`. Both page and group limits count complete rows. Discard partial outputs on error.

| `ListI64` writer | Data page format |
|---|---|
| `write(&mut out, group_rows, page_rows, codec)` | V1 PLAIN |
| `write_encoded(&mut out, group_rows, page_rows, encoding, codec)` | V1 with the column codec applied to the entire page body |
| `write_v2(&mut out, group_rows, page_rows, encoding, codec)` | V2 with uncompressed levels, compression only when values shrink, CRC32 on data and dictionary pages |
| `write_v2_without_crc(&mut out, group_rows, page_rows, encoding, codec)` | V2 with both page checksums omitted |
| `write_v2_indexed(&mut out, group_rows, page_rows, encoding, codec, crc)` | V2 with page indexes and chunk statistics. The final boolean enables CRC32 for both page kinds |

The [indexed writer](parquet/src/list.rt) emits signed INT64 extrema, null counts and both level histograms per page and per chunk. Bounds exclude null elements and empty or absent lists. An all-null page has empty bounds. OffsetIndex counts top-level rows and excludes the dictionary page. Indexes follow all chunks. Use `scan_range` on the resulting file to skip pages. A full `ListI64::read` decodes every page without loading the indexes.

Use `Encoding::Plain`, `Dictionary`, `Delta` or `ByteStreamSplit`. INT64 Delta uses four 64-value miniblocks per block. The decoder also accepts other legal block sizes. Each dictionary covers one row group with the same fallback limits as `FlatI64`. If a list triggers fallback, its entire page switches to PLAIN. Snappy may emit one literal for diverse PLAIN values while compressing the levels on V1. This can miss matches. The [LIST tests](conformance/test_list.py) check both page versions with PyArrow and typed arrow-rs. LZO and legacy LZ4 LIST tests cover same-library round trips only.

Both compact types offer `write_v2_with_bloom`. Append a `bloom_bytes` argument to the indexed call above. The batch equivalent is `write_flat_i64_v2_with_bloom`. A nonzero size selects one split-block bitset per column chunk and must be a multiple of 32 bytes up to 128 MiB. Zero retains the page indexes alone. Only present i64 values contribute, including those written after a dictionary fills. A negative filter result lets `scan_range` skip the group for equality queries. The [tests](conformance/test_compact_index.py) check pruning and compare filters across flat and LIST layouts.

Both compact writers store `ColumnMetaData.encoding_stats` per chunk. For example, a mixed V2 chunk can report one PLAIN dictionary page, 12 RLE_DICTIONARY data pages and four PLAIN data pages. Check the page type as well as the encoding when deciding whether all data pages use the dictionary. The reader exposes the writer's counts in `ColumnInfo.encoding_stats`. Older files may omit them.

For multiple columns, use `read_flat_i64(file, &mut columns)` and `write_flat_i64(&columns, &mut out, group_rows, page_rows, encoding, codec)`. For V2 use `write_flat_i64_v2` or `write_flat_i64_v2_without_crc` with the same arguments. Each `FlatI64` can be required or optional. Column names must be distinct and row counts must agree. Reads reuse the buffers by position. Each dictionary is local to one column chunk.

For example, this column represents `[17, null, -3]`. The row group has three rows and the first page has two.

```rust
use parquet::{Compression, Encoding, FlatI64, Outcome};

fn example() -> Outcome<()> {
    let mut batch = FlatI64 {
        name: "id".to_string(),
        definitions: Some(vec![1, 0, 1]),
        values: vec![17, -3],
    };
    let mut file = Vec::new();
    batch.write(&mut file, 3, 2, Encoding::Dictionary, Compression::Snappy)?;
    batch.read(&file)?;
    assert_eq!(batch.rows(), 3);
    assert_eq!(batch.values, vec![17, -3]);
    Ok(())
}
```

`table.validate_logical_values()` checks selected annotations on decoded physical columns. Run `bazel-bin/cli/pqrt validate-values file.parquet` for the same checks from the command line. Ordinary physical writes also run these checks. They cover signed and unsigned narrow integers, time of day, decimal precision, UTF-8 for STRING, ENUM and JSON, JSON syntax up to 128 levels, and null-only UNKNOWN. For binary decimals the exact threshold calculation is capped at 4,096 digits. Higher precision requires a sufficient byte-length bound. Decoding alone leaves values in physical form. See the [boundary cases](conformance/test_logical.py).

For trusted large inputs, `decode_physical_with_limits(file, PhysicalLimits { max_page_bytes, max_dictionary_output })` accepts explicit byte counts. Each defaults to 512 MiB. The second bound checks the accumulated leaf size when appending dictionary values. Neither is an aggregate memory cap. The full tests need several GiB of free RAM for the Apache large map fixture.

Use `Compression::Lz4Raw` for new files. `Compression::LegacyLz4` emits deprecated Hadoop framing. For compatibility tests, `Encoding::LegacyDictionary` and `Encoding::LegacyLevels` explicitly select deprecated V1 tags. Use the standard dictionary and hybrid encodings for new files. The nested BIT_PACKED fixture agrees with parquet-java. PyArrow 23 decodes different values for that fixture.

## Library

Add `//parquet` and `@rattle//library/std` to a Rattle target in this workspace.

```rust
#![dialect(Rust)]
use parquet::{Column, decode, encode, scan_range};

fn main() {
    let cols = vec![Column { name: "id".to_string(), values: vec![-7, 0, 42] }];
    let bytes = encode(&cols, 131072, 16384).unwrap(); // rows per group and per page
    let table = decode(&bytes).unwrap();
    assert_eq!(table[0].values, cols[0].values);
    let hits = scan_range(&bytes, 0, -7, 0).unwrap();
    assert_eq!(hits.rows, vec![0, 1]);
    assert_eq!(hits.values, vec![-7, 0]);
}
```

### Selective reads and metadata

Range scans take a zero-based leaf index and inclusive bounds. Each match returns the original zero-based file row and a value in storage order. For repeated paths, one row can appear several times. For example, a search for 7 in `[null, [], [7, null, 7], [7]]` returns rows `[2, 2, 3]`. Nulls and empty lists produce no matches. The result does not reconstruct list offsets or MAP entries.

[Repeated scan tests](conformance/test_scan_repeated.py) cover nested LIST and MAP paths. Indexed and V2 pages must begin on a row boundary. An unindexed V1 page may continue the previous row. Histograms, when present, distinguish level positions from top-level rows. Scans accept up to 67,108,864 positions in the selected leaf, counting nulls and empty containers.

| API | Accepted columns | Bounds and results |
|---|---|---|
| `scan_bool_range` | BOOLEAN | `bool`, false before true |
| `scan_range` | Signed INT32 and INT64, including narrow signed annotations | `i64` |
| `scan_unsigned_range` | UINT8, UINT16, UINT32 and UINT64, modern or legacy | `u64` |
| `scan_int96_range` | Legacy INT96 timestamps | `(i32, i64)` signed Julian day and nanoseconds, without epoch conversion |
| `scan_temporal_range` | DATE, TIME and TIMESTAMP | `i64` days for DATE or the stored time unit, without time zone conversion |
| `scan_unscaled_range` | DECIMAL on INT32 or INT64 | Unscaled `i64`, so 123 means 1.23 at scale two |
| `scan_binary_range` | BYTE_ARRAY or FIXED_LEN_BYTE_ARRAY with bytewise or DECIMAL order | `&[u8]` bounds without length prefixes and original bytes as `Vec<u8>` per hit |
| `scan_float_range` | FLOAT16, FLOAT or DOUBLE | `f64` numeric bounds and results. Both zeros compare equal. NaNs never match |
| `scan_nan` | FLOAT16, FLOAT or DOUBLE | No bounds. Returns original NaN bits in the low 16, 32 or 64 bits of each `u64` |

Pass a mutable `Matches` or `Matches<u64>` as the last argument to `scan_range_into` or `scan_unsigned_range_into` to reuse both output vectors. Errors clear the matches and counters.

For binary DECIMAL use big-endian two’s complement integers at the stored scale. Equivalent sign extensions compare equal. For example, at scale two, `&[0xff, 0x83]` and `&[0x83]` both select −1.25. Unannotated binary, STRING, ENUM, JSON, BSON and UUID use unsigned byte order.

Page pruning uses TYPE_ORDER for supported types except INT96, which requires INT96_TIMESTAMP_ORDER. Floating-point columns also support IEEE_754_TOTAL_ORDER. Numeric queries ignore legacy NaN bounds. NaN queries rely on counts for pruning. Equality checks use Bloom filters for integer and bytewise predicates. Binary DECIMAL and floating-point scans avoid single-key probes because equivalent values can have different representations. See the [physical scan tests](conformance/test_scan_physical.py). Without indexes the reader decodes sequentially. Inspect `decoded_pages`, `skipped_pages` and `bloom_skipped_groups` separately.

Use this API with trusted metadata. Wrong bounds or Bloom bits can hide matches. Skipped pages receive no CRC check. See the [corruption and false-positive tests](conformance/test_scan.py).

- `metadata(&bytes)` reads the footer including sort keys, raw statistics, file and column key-value pairs, encoding counts, level histograms and geospatial bounds. Missing counts remain absent.
- `ColumnInfo::page_headers(file)` reads page envelopes, statistics and dictionary order flags without decompressing or validating the payload. `ColumnInfo::page_index(file, leaf, group.rows)` reads page locations, optional borrowed bounds, counts and histograms. Pass the original file and matching leaf.
- `summarize_files(&[("a.parquet", &a), ("b.parquet", &b)])` builds a conventional multi-file `_metadata` summary for trusted PAR1 inputs with byte-identical schemas and matching column orders. It omits file-level properties. `summary_groups(file)` reads relative paths and row counts, requiring one path per group. Neither API opens a path. See the [PyArrow exchange tests](conformance/test_summary.py).

### FILE values

`table.file_references(&["attachments", "list", "element"])` projects a FILE group from a decoded physical table. Use an exact schema path. A `FileEntry` carries repetition and parent definition levels, including placeholders for absent groups and empty lists. Each present `FileReference` borrows its strings and inline bytes. Empty strings are treated as unset. An empty inline byte array is present. Invalid non-null references fail the projection.

`reference.resolve(None)` returns inline bytes when available. For an external object, pass `Some((uri, bytes))` with the exact URI and the whole object. The method prefers inline data and otherwise checks the requested range against the supplied bytes. The caller controls access to external data. No URI fetching, MIME parsing or checksum verification occurs. [Examples and malformed inputs](conformance/test_file_reference.py)

### Physical rewrites

The file-to-file APIs below take trusted, unencrypted input. They preserve group boundaries, keys, sorting hints and supported chunk statistics. They rebuild physical offsets and omit Bloom filters and unknown footer fields. Each leaf gets one data page per group unless you specify a row limit. Statistics are trusted and may be absent.

| API | Data pages | Page statistics and indexes |
|---|---|---|
| `rewrite_with_properties(file, encoding)` | V1 with preferred encoding | Inline statistics, no indexes |
| `rewrite_v2(file)` | Uncompressed PLAIN V2 | Inline statistics, recomputed floating-point NaN counts |
| `rewrite_v2_indexed(file)` | Uncompressed PLAIN V2 | Fresh offset indexes for nonempty groups, including BYTE_ARRAY lengths. Column indexes use eligible bounds for the declared column order. |
| `rewrite_v2_as(file, options, indexed)` | Configurable V2 with optional page CRCs | Rebuild indexes when `indexed` is true, otherwise use inline page statistics. |
| `rewrite_v2_pages(file, options, page_rows, indexed)` | Configurable V2 with at most `page_rows` top-level rows per page | Indexed multi-page chunks get page offsets and eligible bounds for the declared column order. |

The positive row limit keeps every nested record together, including long lists. Each chunk has at most one dictionary. Delta prefixes, packed dictionary indices and byte streams restart on each page. Multi-page chunks retain chunk statistics and omit inline page statistics. With indexing enabled, the writer records each data page's starting row, offset and stored length including its header. BYTE_ARRAY lengths exclude length prefixes.

For multi-page chunks with TYPE_ORDER the writer recomputes ColumnIndex bounds from dense values and null levels for these types.

- Signed and unsigned integer leaves, including repeated leaves, use the declared signedness. DATE, TIME and TIMESTAMP use signed comparisons.
- DECIMAL uses signed unscaled values. INT32 and INT64 use little-endian words. Fixed and variable binary decimals use big-endian two’s complement. The comparison handles sign extension without narrowing the value.
- BOOLEAN and bytewise ordered binary values, including strings and UUIDs, also work in repeated leaves. Empty bytes are distinct from an all-null page.
- FLOAT16, FLOAT and DOUBLE include per-page NaN counts. Bounds exclude NaNs and use −0 for a zero minimum and +0 for a zero maximum. One page whose present values are all NaNs suppresses the entire chunk's ColumnIndex.

With IEEE_754_TOTAL_ORDER the V2 rewriter recomputes floating-point chunk and page extrema from the original bits. It preserves signed zeros and uses ordered NaN bounds only when every present value is a NaN. INT96_TIMESTAMP_ORDER compares signed Julian days and then signed nanoseconds. INT96 never gets a ColumnIndex under TYPE_ORDER.

The writer keeps the source column order. Missing or unsupported orders get offsets only. Single-page TYPE_ORDER chunks still rely on trusted source bounds when non-null values exist.

`PhysicalV2::default()` selects uncompressed PLAIN with CRC32 on dictionary and data pages. The original `rewrite_v2` and `rewrite_v2_indexed` omit CRCs. Select `Plain`, `Dictionary`, `Delta`, `DeltaLength`, `ByteStreamSplit` or `Alp`. Incompatible types fall back to PLAIN. Legacy encodings require V1. A dictionary page always uses the chunk codec. V2 levels stay raw and the data page only uses compression when values shrink. Snappy can skip a match search after sampling fixed-width numeric PLAIN or split bytes. Snappy first tries matching shared prefixes in PLAIN and delta-length binary data and frequent duplicates in 16-byte PLAIN values. For remaining fixed binary PLAIN and split payloads of at least 64 KiB it probes 8 KiB at the start, middle and end. It runs the full search if any region shrinks. On large PLAIN BYTE_ARRAY pages with little compression in a 16 KiB sample, short values can use Snappy copies of repeated length prefixes. Sampling can miss compression opportunities.

```rust
use parquet::{Compression, Encoding, PhysicalV2, rewrite_v2_as};

let options = PhysicalV2 {
    encoding: Encoding::Dictionary,
    codec: Compression::Snappy,
    crc: true,
};
let indexed = rewrite_v2_as(&file, options, true)?;
let paged = parquet::rewrite_v2_pages(&file, options, 8192, true)?;
```

For CLI use, run `bazel-bin/cli/pqrt physical-indexed input.parquet output.parquet dict snappy`. Replace `physical-indexed` with `physical-v2` for inline statistics. Both commands with encoding and codec arguments enable CRCs. Append a positive row limit, for example `dict snappy 8192`, to split pages. [Wire tests](conformance/test_physical_v2.py) span all eight physical types. The tests check ALP with an independent decoder. LZO and legacy LZ4 value round trips use parquet-rt only.

### Other APIs

- `table.variants(&["event"])` reconstructs one optional `VariantRecord` per row from a decoded physical table. The path can include non-repeated parent groups. Metadata is borrowed and the returned binary value is owned. A null Parquet group returns `None`. A present Variant null contains `[0]`. Missing object fields are omitted. Nested lists use three levels with required element groups.
- `table.variant_entries(path)` preserves the repetition and definition levels through the Variant group, including placeholders for null and empty ancestors. Use the full physical path, such as `&["events", "list", "element"]`. The compatibility mode is `table.variant_entries_compatible(path)`. To write optional LISTs containing optional Variant elements, use `encode_variant_lists("events", depth, &entries)` with 1 to 15 LIST layers. The writer infers shredded fields and checks the levels against this specific shape. MAP entries do not carry their keys.
- `table.variants_compatible(path)` tolerates missing value columns and optional field groups. If a residual object includes a shredded key, the shredded field wins even when missing. Keep the default reader for detecting those conflicts. Both APIs reject unsupported shredded types and conflicting scalar or list values.
- `variant_fields(metadata, value)` returns borrowed field names and encoded values in lexical key order. `encode_variants("event", &rows)` writes one uncompressed column with required metadata and value children. The [Apache reference tests](conformance/test_shredding.py) check 124 ordinary files, seven opt-in recoveries and six errors. Run `bazel-bin/cli/pqrt unshred input.parquet output.parquet event` to export just that column.
- `encode_shredded_variants("event", &rows)` infers typed fields recursively. At each path, the first eligible non-null value chooses a scalar type, list or object. The first nonempty object selects up to 16 keys in lexical order. Unselected keys, incompatible values, and subtrees beyond the schema depth limit remain binary. This policy is sensitive to input order. Reassembly can normalize offsets and short strings while preserving the value. The [writer tests](conformance/test_shred_writer.py) check 124 Apache files, mixed rows and schema limits. Run `bazel-bin/cli/pqrt shred input.parquet output.parquet event` to export one column.
- `validate_variant_parts(metadata, value)` validates the binary structure and dictionary references of an unshredded Variant. `validate_variant(record)` accepts concatenated bytes. The validator limits nesting to 128 and runs separately from column decoding.
- `encode_with_index_pages(cols, group_rows, page_rows, payloads)` adds one uncompressed INDEX_PAGE after the data pages of each dense INT64 chunk. Supply one opaque byte vector per chunk in row group then column order. `ColumnInfo::index_page_offset` records its location. The Thrift header has no defined payload format. ColumnIndex and OffsetIndex are separate structures.
- `encode_table_with_bloom` accepts an additional bitset size in bytes per column chunk. Zero disables filters. Use a multiple of 32, up to 128 MiB. Read filters with `ColumnInfo::bloom_filter` and query physical bytes without a length prefix using `might_contain`.
- `decode_physical_compatible(&bytes)` opts into physical recovery and returns a table plus a `Repairs` record. It can discard a terminal incompatible logical annotation on a primitive leaf without a legacy label or decimal metadata, and recover a zero file row count by summing row groups. It validates page counts and values against the resulting counts. Dropped labels also discard order hints. The FLBA12 timestamp fixture is checked as 12 raw bytes per value. No date conversion is implied.
- `decode_physical(&bytes)` returns a table with `rows()` and `columns()`. Each leaf records its path, physical type number, width, level maxima, definition and repetition levels, and dense non-null values. A zero maximum has an empty level vector. BOOLEAN uses one byte per value in memory. Other values use PLAIN bytes, including BYTE_ARRAY length prefixes.
- `read_physical_into(&file, &mut slot)` takes an `Option<PhysicalTable>` initialized to `None`. It reparses the schema, reuses value and level buffers by position, and clears the slot on failure. `table.write_v2(&mut out, options)` reuses the output buffer and writes one group for a nonempty table without statistics, indexes or custom key-value metadata. Call `table.write_v2_pages(&mut out, options, page_rows)` to set a row limit within that group.
- `encode_physical(&table)` rewrites an existing table with its original schema, one row group and one page per column for nonempty tables. It drops file metadata such as key-value pairs, statistics and indexes. It is intended for small test files. `encode_physical_as(&table, encoding)` selects `Encoding::Plain`, `Dictionary`, `Delta`, `DeltaLength`, `ByteStreamSplit` or `Alp` with PLAIN fallback for incompatible types.
- `encode_table(&columns, &fields, group_rows, page_rows)` writes nullable integer tables with checksums. Out-of-range INT32 values are rejected. `encode_table_compressed` takes a final `Compression::Snappy`, `Compression::Gzip`, `Compression::Lzo`, `Compression::Brotli`, `Compression::Zstd` or `Compression::Lz4Raw` argument and keeps individual pages uncompressed when that is smaller.
- `DenseMatrix::read(file)` appends required INT32 and INT64 values to a single column-major `Vec<i64>`. It validates chunk ranges in file order, then decodes each column across all row groups. Use `matrix.column(i)` to borrow a slice. Reading again reuses the values buffer. Discard partial output on error. Use `decode_table` for nullable fields.
- `decode_table` returns `(columns, fields)` in schema order. Each field records its physical width in bytes. For optional columns, check `fields[i].valid[row]` before reading the value. Nulls have a zero placeholder. Required columns have an empty validity vector.
- `decode` and `decode_into` return an error on any null. `encode` requires nonempty, distinct column names and equal lengths.
- `decode_batches` returns owned batches of dense columns. `encode_segments` returns owned byte segments that concatenate to the usual dense file. Both split at row group boundaries and target 4 MiB per column on read or 4 MiB of input on write. All results remain in memory.
- `encode_into` and `decode_into` reuse output buffers. Discard partial output on error.

### Large contiguous buffers

`encode` and `decode` use direct reservation. `encode_with_reservation(&cols, group_rows, page_rows, Reservation::Grow)` and `decode_with_reservation(&bytes, Reservation::Grow)` opt into staged allocation. For a fresh output buffer of at least 16 MiB the library makes a smaller request before reserving the full capacity. On the pinned Rattle heap, this can reduce minor page faults on Linux. It cannot guarantee huge pages or predictable latency.

Prefer buffer reuse for repeated operations when possible. A preliminary growth trial on a fragmented host took about 597 ms for one 64 MiB read. The [separate diagnostic run](reports/growth.md) records its own worst observations and process-level fault counts. The [allocator report](reports/allocators.md) evaluates growth and direct reservation independently.

## Modular encryption

[`crypto`](parquet/src/crypto.rt) implements the [Parquet modular encryption wire format](https://github.com/apache/parquet-format/blob/04d56f291ff963e98bc37ab8100e2fc133ff583c/Encryption.md). The caller supplies a trusted `Provider`. The [test adapter](conformance/test_crypto.py) uses Python cryptography over a pipe, public fixtures and ephemeral handles. It is for conformance testing only. There is no production key manager or built-in AES implementation.

- `decrypt_footer(file, algorithm, prefix, provider)` authenticates footer metadata. `decrypt` takes the same arguments and returns a complete plaintext PAR1 file in memory. Keep these bytes private. Run scans on that file after decryption. `decode_encrypted` returns physical columns. Pass the exact expected AAD prefix, including when stored in the file. Use an empty slice for files without a prefix.
- `encrypt(plain_file, config, provider)` validates a plain file and rebuilds its chunks. Use `Encryption` with public key IDs, an explicit algorithm, prefix and footer policy. An empty column policy list selects uniform encryption with an encrypted footer. Signed plaintext footers require an explicit `Separate` or `Plaintext` policy for every leaf. Output retains row groups, schema, value encodings, compression and column orders. It drops statistics in the footer, sort keys and key-value metadata.
- The provider must authorize key IDs, generate fresh file IDs and nonces, verify GCM tags before releasing plaintext and enforce invocation limits across files. The writer also caps total seals per file at 2³². CTR page bodies and public columns lack cryptographic integrity. A signed footer exposes metadata.
- The [tests](conformance/test_crypto.py) check all 14 encrypted Apache files against parquet-java, including external key material. V1 output is checked with parquet-java. Nested V2 encrypts the full page body including levels and passes PyArrow 23 in both directions. parquet-java 1.18.2 failed to authenticate that V2 fixture. Use V1 for that reader.
- [Index and Bloom tests](conformance/test_crypto_aux.py) compare both directions with parquet-java. Transcoding relocates page offsets and sizes and preserves supported split-block filters. For encrypted columns, both algorithms use GCM for ColumnIndex, OffsetIndex, the Bloom header and the bitset. A ColumnIndex requires an OffsetIndex. Public columns keep their indexes and filters public.

## Native build and tests

Place [Rattle at the pinned revision](conformance/pins.sh) beside this repository. Follow the [bootstrap instructions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) if `../rattle/rattle/build/rattle` is missing. A source bootstrap can take several hours. Use Bazel 9.3.1 on PATH or set `BAZEL`. The scripts also detect `../rattle/rattle/build/bazel`.

```sh
# Rattle only
bazel test //cli:pqrt //parquet:parquet_test

# Full checks, with Cargo, liblzo2, Python 3.12, JDK 21, curl and Git
python3 -m venv .venv
.venv/bin/pip install -r conformance/requirements.txt
./check.sh
```

The full check fetches pinned Apache fixtures and checksum-verified Java dependencies into `.cache/`. It runs the native Rattle build, unit tests, cross-implementation tests, seeded round trips and corpus checks. Use `./check.sh --update` to regenerate reports and review the diff when coverage changes.

## What the checks establish

| Evidence | Scope |
|---|---|
| [Interoperability](reports/compatibility.md) | 25 writer/reader pairs across Rattle, arrow-rs, PyArrow, DuckDB and parquet-java for a shared dense INT64 fixture |
| [Apache fixtures](conformance/test_corpus.py) | Both the integer and physical APIs scan 261 files. The [corpus report](reports/compatibility.md) separates independent value checks through both APIs from unsupported inputs and CRC rejections. |
| [Specification](reports/coverage.md) | Each of the 239 members in the pinned Thrift schema has linked read and write tests. The [independent reader](conformance/idl.py) loads Apache’s IDL with thriftpy2. Links cover specific examples and exclude behavioral rules in the prose specification. |
| [Native contracts](reports/verification.md) | AnTT checks file version recognition, slice bounds and the INT64 writer page size. Whole-file correctness remains open. |

The [hosted workflow](.github/workflows/ci.yml) runs a **portable** suite. It blanks Rattle-specific attributes and proof clauses in temporary copies, adapts the CLI exit status and builds the shared function bodies with rustc and LLVM coverage instrumentation. The 95% gate measures executable library lines, excluding the CLI and test files. Only the native build checks Rattle contracts.

## Benchmark

```sh
./run.sh --check-only
./run.sh --cpu 6 --csv samples.csv
./run.sh --cpu 6 --reuse --csv reuse.csv
```

Omit `--cpu` to use the first CPU allowed by the process. Read times use identical arrow-rs files. Write times use identical values and verified page boundaries. Timers exclude process startup and file I/O. See the [allocator matrix](reports/allocators.md) and [reproduction commands](perf/README.md) for stock, reused and tuned runs against low-level arrow-rs. That matrix covers uncompressed required INT64.

The [indexed UINT64 scans](reports/uint-scan.md) and [repeat](reports/uint-scan-repeat.md) check exact row numbers and values from the same PyArrow files. On a busy shared host, both runs passed the [strict check](perf/README.md#indexed-uint64-scans) against low-level arrow-rs in 96/96 pooled comparisons across four allocation policies. Median ratios were 1.543× and 1.561×. Each run led in all three rounds for 95 of 96 comparisons. These timings cover reads of one required UINT64 column.

The [nullable LIST of UINT64 scans](reports/list-scan.md) and [repeat](reports/list-scan-repeat.md) led low-level arrow-rs in all 96 pooled comparisons on a busy shared host. Median ratios were 1.615× and 1.620×. Both passed the [strict check](perf/README.md#indexed-list-of-uint64-scans). The first run led in every round for 95 comparisons and the repeat for 94. These timings measure predicate reads and include duplicate row positions.

The [mixed binary run](reports/binary-mixed.md) and [repeat](reports/binary-mixed-repeat.md) test skewed and shared-prefix data on a busy shared host. Across four [buffer and allocator policies](perf/README.md#mixed-binary-distributions), parquet-rt led low-level arrow-rs in all 128 pooled comparisons in both runs. Median ratios were 5.51× and 5.84× for reads and 3.34× and 3.52× for writes. Two individual rounds fell behind in the first run. The readers return different native representations. Three of 16 files were larger with parquet-rt, by up to 3.26%.

The [nullable binary comparison](reports/binary.md) and [repeat](reports/binary-repeat.md) cover BYTE_ARRAY and 16-byte FIXED_LEN_BYTE_ARRAY with eight V2 pages. On a busy shared host parquet-rt led typed arrow-rs in all 128 pooled comparisons in each run. Median ratios were 5.59× and 5.40× for reads and 3.67× and 3.97× for writes. One individual round fell behind at 0.959×. The [method](perf/README.md#nullable-binary-columns) explains the native result formats, allocator controls and Snappy decisions.

The [nullable FLOAT and DOUBLE comparison](reports/nullable-floats.md) uses one optional leaf, 32 V2 pages and 20% null probability. On a busy shared host parquet-rt led typed arrow-rs in all 128 pooled comparisons and in every round for 127. The median of the 64 ratios per operation was 1.91× for reads and 13.21× for writes. The narrowest pooled lead was 1.003× on periodic uncompressed DOUBLE byte stream split reads with only glibc tuned. Both writers omit CRCs. [Reproduction and controls](perf/README.md#nullable-float-and-double) cover the in-memory level formats, output reuse, allocation policies and actual Snappy compression.

The [physical FLOAT and DOUBLE comparison](reports/floats.md) covers required columns, one V2 page, PLAIN and byte stream split, uncompressed and Snappy, with CRCs disabled. On a busy shared host parquet-rt led typed arrow-rs in all 128 comparisons across all three rounds. Median ratios across four allocation profiles were 1.56× for reads and 3.28× for writes. The [methodology and baseline](perf/README.md#physical-float-and-double) describe bitwise verification, compression and allocation policies.

The [compact INT64 matrix](reports/flat.md) compares nullable, dictionary and Snappy workloads against the typed arrow-rs column API under the same four allocation policies. It reports compressed file sizes, pooled timing ratios and how often the lead holds across all three rounds.

The [indexed INT64 run](reports/flat-indexed.md) and [repeat](reports/flat-indexed-repeat.md) compare full reads and indexed writes for required, nullable and mixed eight-column files. Across [four allocation policies](perf/README.md#indexed-compact-int64), both runs led typed arrow-rs in all 192 pooled comparisons. Median ratios were 1.959× and 1.964× for reads and 3.950× and 4.355× for writes. The first run trailed in two individual rounds. The repeat led in every round. Six of 24 files were 153 bytes larger. Writers differ in optional metadata and Snappy decisions. CRCs and Bloom filters are disabled for timing.

The [compact V2 comparison](reports/flat-v2.md) covers 32 required and nullable INT64 inputs across four encodings, uncompressed or Snappy. Both writers omit CRCs. On a busy shared host, parquet-rt led low-level arrow-rs in all 128 read and 128 write comparisons using pooled medians. Median ratios were 1.84× for reads and 2.91× for writes. Only uncompressed BYTE_STREAM_SPLIT writes of random required values with reused buffers trailed in one round. The [profile breakdown](perf/README.md#compact-int64-with-v2-data-pages) includes compression tradeoffs and earlier runs.

The [dictionary fallback comparison](reports/flat-fallback.md) uses flat INT64 chunks with a 512 KiB dictionary, 12 dictionary-encoded V1 pages and four PLAIN pages. Both readers use the same arrow-rs files. Across four allocation policies on a busy shared host, parquet-rt led all 64 pooled comparisons and 62 in all three rounds. The median of 32 pooled ratios per direction was 1.46× for reads and 3.38× for writes. Two reads of nullable random data without compression each lost one round, with buffer reuse and with glibc tuning alone. All eight files were slightly smaller (0.02–0.18%). The [original run](https://github.com/relationalproof/parquet-rt/blob/e78f7b810b4f6447a05ad5a266f010273c96faa8/reports/flat-fallback.md) lost all 32 pooled reads.

The [LIST dictionary fallback comparison](reports/list-fallback.md) matches two groups of 16 data pages, each switching to PLAIN on page 13. The 24 inputs span three list shapes, ordered and random keys, V1 and V2, and uncompressed and Snappy files. On a busy shared host, parquet-rt led typed arrow-rs in all 192 pooled comparisons and 189 in all three rounds. The median of 96 pooled ratios per direction was 1.85× for reads and 2.24× for writes. Two V1 Snappy writes and one uncompressed V2 read lost the third round on short lists. All 24 files were 0.05–2.29% smaller. In the V2 Snappy cases parquet-rt compressed 78 of 192 data pages and arrow-rs compressed all 192. Both readers used the same arrow-rs files. Both writers omitted value statistics, page indexes and CRCs.

At a fixed 8 MiB across 2, 8, 32 and 128 columns, [separate vectors](reports/widths.md) led in 28 of 32 pooled comparisons. Fresh reads of 32 and 128 columns lost when glibc was tuned. With [one column-major vector](reports/matrix.md) on both sides, parquet-rt led in all 32 comparisons in each of three rounds. Both runs used the same writer API. These are local measurements of required INT64 pages. Nested and Variant workloads are outside these comparisons.

The [nullable batch comparison](reports/nullable.md) fixes the total at 262,144 cells with 20% null probability and varies the width from 2 to 128 columns. Both readers produce compact values and i16 definitions. With PLAIN or dictionary plus Snappy, parquet-rt led typed arrow-rs in all 64 read and write comparisons across all three rounds on the reported machine. This run uses smaller pages and fewer cells than the required INT64 comparisons above.

The [nullable LIST comparison](reports/lists.md) covers three length distributions, null and empty lists, and nullable INT64 items. On this host, parquet-rt led low-level arrow-rs in all 24 comparisons in each of three rounds. Pooled median ratios ranged from 1.52× to 2.47× for reads and 3.46× to 6.80× for writes. Each row group used one uncompressed PLAIN V1 page. This comparison does not measure Variant reconstruction.

The [LIST encoding comparison](reports/list-codecs.md) repeats PLAIN and adds dictionary encoding, each with and without Snappy. On this host, parquet-rt led in all 96 comparisons in each of three rounds. The median of the 48 pooled speed ratios was 1.70× for reads and 3.24× for writes. The widest uncompressed lists produced larger files than arrow-rs with both encodings. The CPU was pinned on a shared machine, so individual timings can vary. This matrix covers V1 with one data page per row group and excludes V2, delta and byte stream split.

The [indexed V2 LIST comparison](reports/list-indexed.md) and [repeat](reports/list-indexed-repeat.md) measure full-column reads and writes with 32 data pages per file. Across [four allocation policies](perf/README.md#indexed-v2-list-of-int64), parquet-rt led typed arrow-rs in all 128 pooled comparisons in both runs. Median ratios were 2.100× and 2.123× for reads and 1.838× and 1.877× for writes. Three writes in the first run and one in the repeat trailed for a single round. Both writers emit indexes and chunk statistics. Their Snappy compression decisions differ. Full reads skip the indexes.

The [V2 LIST comparison](reports/list-v2.md) covers PLAIN, dictionary, byte stream split and two delta inputs across three length distributions and four buffer and allocator profiles. On a busy shared host, parquet-rt led typed arrow-rs in all 120 comparisons in each of three rounds. Across 60 pooled ratios per direction, the median was 1.866× for reads and 3.907× for writes. Both writers omitted CRCs and wrote one uncompressed data page per row group. The default `write_v2` still emits CRCs.

The [V2 Snappy comparison](reports/list-v2-snappy.md) covers 27 inputs and the same four profiles. All 216 comparisons led in each of three rounds. Median ratios across 108 pooled comparisons per direction were 1.982× for reads and 2.901× for writes.

Across both LIST matrices all 42 parquet-rt files were smaller than the corresponding arrow-rs files. Sizes increased by up to 1.29% compared with earlier parquet-rt runs. The [profile breakdown](perf/README.md#snappy-v2-list-value-encodings) links the older results. These comparisons time full LIST reads and writes with compact values and levels.

V2 leaves level bytes uncompressed. With Snappy enabled, parquet-rt compressed 70 of 108 data pages and arrow-rs compressed all 108. Both readers used the same arrow-rs files. For the 12 periodic inputs, both writers compressed every data page. Across those 96 comparisons, the median ratios were 2.039× for reads and 3.626× for writes. Both writers omitted CRCs, statistics and indexes.

## License

parquet-rt is licensed under the [Apache License, Version 2.0](LICENSE).
The Brotli dictionary data comes from google/brotli and is used under the [MIT license](third_party/brotli/LICENSE).
