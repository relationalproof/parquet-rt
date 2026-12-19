# Native verification

3 of 10 tracked functional obligations have total contracts checked
by the native Rattle build. Open items are a roadmap. This inventory is not
a proof of Parquet conformance. Only the native [check](../check.sh) runs
Bazel and AnTT. Hosted portable coverage cannot certify proofs.

| Obligation | Contract |
|---|---|
| File metadata version predicate | [bounds.known_version](../parquet/src/bounds.rt) |
| Overflow-free offset plus length check | [bounds.contains](../parquet/src/bounds.rt) |
| Positive INT64 writer page size fits i32 | [plain.page_size](../parquet/src/plain.rt) |
| Compact Protocol parser totality | open |
| Hybrid levels reproduce validity | open |
| PLAIN integer values round-trip | open |
| Checksum matches the CRC-32 specification | open |
| Reader returns the table specified by valid input bytes | open |
| Writer produces valid Parquet with equivalent values | open |
| Whole-file round-trip preserves the input table | open |
