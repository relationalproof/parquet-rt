#!/usr/bin/env bash
# Native verification plus the compatibility checks that back the reports.
set -euo pipefail
cd "$(dirname "$0")"
source conformance/pins.sh
if [[ -x .venv/bin/python3 ]]; then
    export PATH="$PWD/.venv/bin:$PATH"
fi
if ! javac -version >/dev/null 2>&1 && [[ -x "$HOME/.local/share/mise/installs/java/temurin-21/bin/javac" ]]; then
    export PATH="$HOME/.local/share/mise/installs/java/temurin-21/bin:$PATH"
fi
if [[ $(git -C ../rattle rev-parse HEAD) != "$RATTLE_REV" ]]; then
    echo "Expected ../rattle at $RATTLE_REV" >&2
    exit 1
fi
if grep -En '(proved[[:space:]]*=[[:space:]]*False|unproved|axioms)' parquet/BUILD.bazel cli/BUILD.bazel; then
    echo 'Review verification settings before making proof claims' >&2
    exit 1
fi
./run.sh --check-only
./conformance/fetch.sh
./conformance/java.sh
unset PQR
python3 -m conformance.report "$@"
