"""Check executable lines in the Rust-compatible library bodies only."""
import json
from pathlib import Path
import sys

data = json.load(sys.stdin)["data"][0]
files = {Path(f["filename"]).stem: f["summary"] for f in data["files"]}
expected = {f.stem for f in Path("parquet/src").glob("*.rt")} - {"tests", "lib"}
if not expected.issubset(files):
    sys.exit(f"missing instrumentation: {expected - set(files)}")
lines = [files[k]["lines"] for k in sorted(expected | ({"lib"} & set(files)))]
covered = sum(item["covered"] for item in lines)
total = sum(item["count"] for item in lines)
print(f"Portable library line coverage: {covered}/{total} ({100 * covered / total:.2f}%)")
if 100 * covered < 95 * total:
    sys.exit("coverage below 95%")
