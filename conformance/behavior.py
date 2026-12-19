"""Selected behaviors from the prose chapters, independent of the IDL inventory."""

# Chapter, exercised behavior, required passing tests, residual scope.
CASES = [
    ("README.md#file-format", "Footer length, schema paths and chunk sizes",
     "dense_wire_fields corrupt_metadata summary_files", "In-file chunks must follow schema order. Summary paths are labels only."),
    ("README.md#nested-encoding", "Separate repetition and definition streams, empty lists and nulls",
     "nested packed_levels v2_properties", "No reconstruction of arbitrary nested logical objects."),
    ("README.md#checksumming", "Check page bodies including dictionaries and reject corrupted data",
     "checksum corrupt_dictionary_checksum skip_crc_only_for_pruned_pages", "A selective read checks only visited pages."),
    ("BinaryProtocolExtensions.md", "Skip a binary footer field at ID 32767 and reject a truncated payload",
     "binary_extension", "Unknown extensions are dropped on rewrite."),
    ("LogicalTypes.md", "Preserve annotations, validate selected physical types and FILE structure",
     "schema_annotations invalid_logical_type file_groups invalid_file_groups", "No general logical conversion or value validation."),
    ("LogicalTypes.md#file", "Interpret FILE sibling levels, null references, empty inline data and locator constraints",
     "file_references file_levels file_constraints file_locator_combinations file_parent_consistency", "External bytes must be supplied by the caller. No URI, MIME or checksum verification."),
    ("Encodings.md", "Round-trip physical encodings and read legacy dictionary tags",
     "write_encodings dictionary_wire_fields legacy_dictionary", "No exhaustive encoding, type and page-version cross product."),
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
    ("VariantShredding.md", "Preserve the physical schema and Variant version label",
     "extended_annotations", "No logical shredding or object reconstruction."),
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
