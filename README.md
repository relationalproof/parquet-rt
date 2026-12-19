# parquet-rt

[![Portable conformance](https://github.com/relationalproof/parquet-rt/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/relationalproof/parquet-rt/actions/workflows/ci.yml)
[![Portable line coverage gate](https://img.shields.io/badge/portable%20line%20gate-%E2%89%A595%25-287444)](conformance/lines.py)
[![Rattle](https://img.shields.io/badge/Rattle-3237c1496-5845a0)](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
[![Parquet specification reference](https://img.shields.io/badge/Parquet%20spec-2.14.0-006b8f)](reports/coverage.md)
[![arrow-rs benchmark](https://img.shields.io/badge/arrow--rs-60.2.0-orange)](reports/performance.md)

An experimental, in-memory Apache Parquet library written in [Rattle](https://github.com/anthropics/rattle) for x86-64 Linux. It reads flat signed integer columns and writes required INT64 tables. The project tracks interoperability, executable line coverage, and checked contracts separately.

[繁體中文](README.zh-TW.md) · [Feature evidence](reports/coverage.md) · [Compatibility](reports/compatibility.md) · [Proofs](reports/verification.md) · [Benchmarks](reports/performance.md)

## Supported files

| Capability | Read | Write |
|---|---|---|
| Physical types | INT32 widened to i64, INT64 | INT64 |
| Flat columns | Required and optional, including all-null pages | Required |
| File metadata version | 1 and 2 | 1 |
| Data pages | V1 and V2, including empty pages | V1 |
| Encoding | PLAIN values, hybrid RLE / bit-packed definition levels | PLAIN values |
| Compression | Uncompressed | Uncompressed |
| Page CRC32 | Checked when present | Omitted |

Use trusted test data. This is a subset of the format. The reader expects increasing Thrift field IDs and non-overlapping, in-file chunks in schema order. It accepts unannotated integers and matching legacy signed annotations. Nested fields, dictionary encoding, compression, encryption, general logical types and query pushdown remain open. Tables containing optional columns are limited to 67,108,864 cells.

## Library

Add `//parquet` and `@rattle//library/std` to a Rattle target in this workspace.

```rust
#![dialect(Rust)]
use parquet::{Column, decode, encode};

fn main() {
    let cols = vec![Column { name: "id".to_string(), values: vec![-7, 0, 42] }];
    let bytes = encode(&cols, 131072, 16384).unwrap(); // rows per group and per page
    let table = decode(&bytes).unwrap();
    assert_eq!(table[0].values, cols[0].values);
}
```

- `decode_table` returns `(columns, fields)` in schema order. Each field records its physical width in bytes. For optional columns, check `fields[i].valid[row]` before reading the value. Nulls have a zero placeholder. Required columns have an empty validity vector.
- `decode` and `decode_into` return an error on any null. `encode` requires nonempty, distinct column names and equal lengths.
- `encode_into` and `decode_into` reuse output buffers. Discard partial output on error.

## Native build and tests

Place [Rattle at the pinned revision](conformance/pins.sh) beside this repository. Follow the [bootstrap instructions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) if `../rattle/rattle/build/rattle` is missing. A source bootstrap can take several hours. Use Bazel 9.3.1 on PATH or set `BAZEL`. The scripts also detect `../rattle/rattle/build/bazel`.

```sh
# Rattle only
bazel test //cli:pqrt //parquet:parquet_test

# Full checks, with Cargo, Python 3.12, JDK 21, curl and Git
python3 -m venv .venv
.venv/bin/pip install -r conformance/requirements.txt
./check.sh
```

The full check fetches pinned Apache fixtures and checksum-verified Java dependencies into `.cache/`. It runs the native Rattle build, unit tests, cross-implementation tests, seeded round trips and corpus checks. Use `./check.sh --update` to regenerate reports and review the diff when coverage changes.

## What the checks establish

| Evidence | Scope |
|---|---|
| [Interoperability](reports/compatibility.md) | 25 writer/reader pairs across Rattle, arrow-rs, PyArrow, DuckDB and parquet-java for a shared dense INT64 fixture |
| [Apache fixtures](conformance/test_corpus.py) | 261 files scanned, 4 decoded with value checks and 1 verified CRC rejection. The other 256 rejections are recorded individually. |
| [Specification](reports/coverage.md) | Named tests for selected read and write features, with gaps left visible |
| [Native contracts](reports/verification.md) | AnTT checks file version recognition, slice bounds and the INT64 writer page size. Whole-file correctness remains open. |

The [hosted workflow](.github/workflows/ci.yml) runs a **portable** suite. It blanks Rattle-specific attributes and proof clauses in temporary copies, adapts the CLI exit status and builds the shared function bodies with rustc and LLVM coverage instrumentation. The 95% gate measures executable library lines, excluding the CLI and test files. Only the native build checks Rattle contracts.

## Benchmark

```sh
./run.sh --check-only
./run.sh --cpu 6 --csv samples.csv
./run.sh --cpu 6 --reuse --csv reuse.csv
```

Omit `--cpu` to use the first CPU allowed by the process. Read times use identical arrow-rs files. Write times use identical values and verified page boundaries. Timers exclude process startup and file I/O. The [native measurements](reports/performance.md) cover uncompressed required INT64 only. An [earlier allocator experiment](results/README.md) shows how memory allocation can reverse the ranking on large tables.
