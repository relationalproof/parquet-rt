#!/usr/bin/env bash
# Hosted CI can run this without building the experimental Rattle compiler.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 conformance/portable.py
tools=$(rustc --print sysroot)/lib/rustlib/$(rustc -vV | sed -n 's/^host: //p')/bin
export PATH="$tools:$PATH"
dir=$(mktemp -d "$PWD/.cache/profiles.XXXXXX")
export PQR="$PWD/.cache/portable/pqrt" LLVM_PROFILE_FILE="$dir/%m.profraw"
.cache/portable/unit
python3 -m unittest discover -v conformance
llvm-profdata merge -sparse "$dir"/*.profraw -o "$dir/merged"
coverage=(-instr-profile="$dir/merged" .cache/portable/unit -object "$PQR" -ignore-filename-regex='(tests|main)\.rs$')
llvm-cov report "${coverage[@]}"
llvm-cov export -summary-only "${coverage[@]}" | python3 conformance/lines.py
