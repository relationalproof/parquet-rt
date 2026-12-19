#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
bazel_bin=${BAZEL:-../rattle/rattle/build/bazel}
if [[ ! -x $bazel_bin && -z ${BAZEL:-} ]]; then
    bazel_bin=bazel
fi
"$bazel_bin" test //cli:pqrt //parquet:parquet_test
cargo_cmd=(cargo)
if ! cargo --version >/dev/null 2>&1 && command -v mise >/dev/null; then
    cargo_cmd=(mise x rust@1.100.1 -- cargo)
fi
"${cargo_cmd[@]}" build --locked --release --manifest-path arrow/Cargo.toml --target-dir arrow/target
python3 bench.py "$@"
