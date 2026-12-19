#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 perf/heap.py
bazel_bin=${BAZEL:-../rattle/rattle/build/bazel}
if [[ ! -x $bazel_bin && -z ${BAZEL:-} ]]; then bazel_bin=bazel; fi
"$bazel_bin" test --override_module="rattle=$PWD/.cache/retained/rattle" //cli:pqrt //parquet:parquet_test
install -m 755 bazel-bin/cli/pqrt .cache/pqrt-retained
# Keep bazel-bin pointing at the normal build for ordinary CLI users.
"$bazel_bin" build //cli:pqrt
