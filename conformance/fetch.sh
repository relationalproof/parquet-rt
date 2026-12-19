#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source conformance/pins.sh
mkdir -p .cache
checkout_fixture() {
    local repo=$1 rev=$2 path=.cache/$1
    if [[ ! -d "$path/.git" ]]; then
        git init -q "$path"
        git -C "$path" remote add origin "https://github.com/apache/$repo.git"
    fi
    if [[ $(git -C "$path" rev-parse --verify HEAD 2>/dev/null || true) != "$rev" ]]; then
        git -C "$path" fetch -q --depth=1 origin "$rev"
        git -C "$path" checkout -q --detach "$rev"
    fi
    if [[ -n $(git -C "$path" status --porcelain --untracked-files=all) ]]; then
        echo "Modified fixture checkout: $path" >&2
        exit 1
    fi
}
checkout_fixture parquet-format "$FORMAT_REV"
checkout_fixture parquet-testing "$TESTING_REV"
