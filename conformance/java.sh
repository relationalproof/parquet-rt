#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .cache/java .cache/classes
while read -r digest artifact; do
    dest=".cache/java/${artifact##*/}"
    if [[ ! -e "$dest" ]]; then
        # GitHub runners sometimes share a rate-limited Maven Central egress IP.
        curl -fsSL --retry 1 "https://repo.maven.apache.org/maven2/$artifact" -o "$dest.part" ||
            curl -fsSL --retry 3 "https://maven-central.storage-download.googleapis.com/maven2/$artifact" -o "$dest.part"
        echo "$digest  $dest.part" | sha256sum -c --status
        mv "$dest.part" "$dest"
    fi
    echo "$digest  $dest" | sha256sum -c --status
done < conformance/jars.sha256
javac -cp '.cache/java/*' -d .cache/classes conformance/Interop.java
