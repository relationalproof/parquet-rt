"""Selected behaviors from the prose chapters, independent of the IDL inventory."""

# Chapter, exercised behavior, required passing tests, residual scope.
CASES = [
    ("README.md#file-format", "Footer length, schema paths and chunk sizes",
     "dense_wire_fields corrupt_metadata summary_files", "In-file chunks must follow schema order. Summary paths are labels only."),
    ("README.md#nested-encoding", "Separate repetition and definition streams, empty lists and nulls",
     "nested packed_levels v2_properties", "No reconstruction of arbitrary nested logical objects."),
    ("LogicalTypes.md#lists", "Read required, optional and legacy INT64 lists and write nullable lists",
     "list_interop list_encoded_reads list_invalid_levels list_page_continuation list_v2_counts list_padding list_required_and_legacy list_dimension_bounds list_bit_packed_levels",
     "Compact reads normalize primitive lists to nullable lists and elements. The writer emits optional three-level lists with nullable elements."),
    ("Encodings.md#RLE", "Mix packed and RLE repetition levels at non-aligned row boundaries",
     "list_hybrid_repetitions list_hybrid_header_cost",
     "The compact LIST writer considers repeated runs on pages averaging at least 24 positions per row."),
    ("Encodings.md", "Encode INT64 lists with PLAIN, RLE_DICTIONARY, DELTA_BINARY_PACKED and BYTE_STREAM_SPLIT on V1 and V2",
     "list_dictionary list_dictionary_fallback list_value_encodings list_v2_wire",
     "The compact LIST writer uses the modern RLE_DICTIONARY tag."),
    ("Encodings.md#DICTIONARY", "Keep complete dictionary pages and switch to PLAIN on the first overflowing page",
     "flat_dictionary_prefix flat_dictionary_offsets list_dictionary_prefix list_dictionary_offsets list_dictionary_fallback fallback_layout mixed_list_pages",
     "Compact INT64 writers use at most 65,536 keys. LIST pages keep whole rows. Each new column chunk resets the dictionary."),
    ("Encodings.md#DICTIONARY", "Check compact page encoding counts against page headers and validate multipage LIST levels",
     "list_encoding_counts list_page_level_oracle list_hybrid_multi_page mixed_list_pages flat_page_local_ids_and_levels",
     "The test harness checks actual pages. Footer-only readers expose the writer's optional counts without verifying the payloads."),
    ("Encodings.md#delta-encoding-delta_binary_packed--5", "Exchange INT64 delta widths 0 through 64 and verify V2 pages without CRCs",
     "list_delta_widths list_v2_without_crc",
     "The matched layout uses four 64-value miniblocks. The reader accepts other legal block sizes."),
    ("Compression.md", "Check LIST level placement, V2 checksums, Snappy literals and block codec round trips",
     "list_snappy_literal_tail list_snappy_fragments list_snappy_v2_fragments list_v2_snappy_flags list_compression list_v2_wire",
     "LZO and legacy LZ4 LIST files have same-library round trips only."),
    ("README.md#checksumming", "Check page bodies including dictionaries and reject corrupted data",
     "checksum corrupt_dictionary_checksum skip_crc_only_for_pruned_pages", "A selective read checks only visited pages."),
    ("BinaryProtocolExtensions.md", "Skip a binary footer field at ID 32767 and reject a truncated payload",
     "binary_extension", "Unknown extensions are dropped on rewrite."),
    ("LogicalTypes.md", "Preserve annotations, validate selected physical types and FILE structure",
     "schema_annotations invalid_logical_type file_groups invalid_file_groups", "No general logical conversion."),
    ("LogicalTypes.md#decimal", "Check decimal precision for integer and big-endian binary storage",
     "decimal_values large_decimal_limit", "Exact binary threshold construction stops at 4096 digits."),
    ("LogicalTypes.md#time", "Check time-of-day and narrow signed and unsigned integer ranges",
     "time_values integer_values", "No timestamp or time zone conversion."),
    ("LogicalTypes.md#json", "Validate UTF-8 text, JSON grammar and null-only UNKNOWN values",
     "text_and_null_values json_documents", "JSON nesting is limited to 128. No BSON validation."),
    ("LogicalTypes.md#file", "Interpret FILE sibling levels, null references, empty inline data and locator constraints",
     "file_references file_levels file_constraints file_locator_combinations file_parent_consistency", "External bytes must be supplied by the caller. No URI, MIME or checksum verification."),
    ("Encodings.md", "Round-trip physical encodings and read legacy dictionary tags",
     "write_encodings dictionary_wire_fields legacy_dictionary", "No exhaustive encoding, type and page-version cross product."),
    ("Encodings.md", "Exchange compact signed INT64 values, optional levels and dictionary indices",
     "flat_interop flat_edges flat_snappy_pages flat_invalid_batches flat_encoded_reads batch_interop", "Compact columns write V1 with optional Snappy compression."),
    ("AlpEncoding.md", "Decode Apache pages and reconstruct emitted floating-point vectors independently",
     "apache_alp write_alp", "The independent writer check covers single-page required floats."),
    ("Compression.md", "Read compressed blocks and round-trip typed values with V2 levels outside compression",
     "block_codecs write_compressed v2_wire_fields", "No external ZSTD dictionaries. Compressed writes target integers."),
    ("PageIndex.md", "Check page ranges, null-only pages, overlapping bounds and ordered sequences",
     "read_page_indexes ordered_index_writer invalid_page_indexes", "Ordering declarations are trusted."),
    ("PageIndex.md", "Prune pages, preserve global positions and fall back when indexes are absent",
     "selective_scan scan_guardrails physical_indexes", "Filtering targets one flat signed integer leaf."),
    ("BloomFilter.md", "Check split-block bytes and reject false positives by comparing candidate values",
     "bloom_bitset bloom_group_pruning", "Group pruning covers signed integer equality."),
    ("Encryption.md", "Authenticate encrypted and signed footers and exchange data pages through a provider",
     "authenticated_footer signed_mixed encrypted_v2 reject_corrupt_modules", "Encrypted auxiliary indexes and filters remain open. V2 has a parquet-java compatibility gap."),
    ("Geospatial.md", "Read and preserve XY, Z and M bounds and geometry type codes",
     "geospatial_statistics geo_rewrite", "No validation of geometry payloads or recalculation of bounding boxes."),
    ("VariantEncoding.md", "Validate binary metadata, dictionary references and value structure",
     "binary_variants malformed_variants", "No full semantic conversion of Variant primitives."),
    ("VariantShredding.md", "Reassemble primitive, array and partial object values and distinguish absent fields from nulls",
     "extended_annotations shredded_records shredded_large_arrays shredded_schema_order variant_entries variant_map_entries variant_ancestor_consistency",
     "Repeated paths return levels per occurrence. The nested writer accepts optional LIST ancestors only."),
    ("VariantShredding.md#objects", "Reject conflicts and isolate recovery of seven invalid layouts",
     "shredded_rejections shredded_recovery", "Recovery favors shredded keys over overlapping residual keys."),
    ("VariantShredding.md#value-shredding", "Write unshredded VARIANT(1) and compare original binary reference records",
     "unshred_writer", "Writer creates one optional Variant column."),
    ("VariantShredding.md#shredded-value-types", "Infer typed columns and preserve incompatible values and unselected object keys",
     "shred_scalars shred_records shred_mixed shred_lists shred_key_bound shred_residual_keys",
     "Inference selects up to 16 keys per object from the first nonempty sample and respects the 32-level schema limit."),
]


def behavior(spec, revision, passed):
    chapters = {p.name for p in spec.glob("*.md")} - {"CONTRIBUTING.md", "CHANGES.md"}
    tracked = {chapter.split("#")[0] for chapter, *_ in CASES}
    if chapters != tracked:
        raise ValueError(f"review prose chapter inventory: {chapters ^ tracked}")
    out = [
        "# Selected format behaviors", "",
        "These examples track behavior separately from the [Thrift inventory](coverage.md).",
        "The runner checks that every top-level format chapter has an entry and every linked",
        "test passed. A chapter can contain many more rules than the examples below.",
        "There is no percentage score for prose requirements.", "",
        "| Apache chapter | Exercised behavior | Passing tests | Limits |",
        "|---|---|---|---|",
    ]
    for chapter, claim, tests, limits in CASES:
        url = f"https://github.com/apache/parquet-format/blob/{revision}/{chapter}"
        links = ", ".join(f"[{test}](../{passed['test_' + test]})" for test in tests.split())
        out.append(f"| [{chapter.split('#')[0]}]({url}) | {claim} | {links} | {limits} |")
    return "\n".join(out) + "\n"
