"""Execute evidence tests before generating or checking the coverage reports."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tomllib
import unittest

from conformance.behavior import behavior
from conformance.performance import performance
from conformance.requirements import requirements
from conformance.thrift import inventory, expand_evidence
from conformance.test_compatible import COMPATIBLE
from conformance.test_crypto import FILES as ENCRYPTED_FILES
from conformance.test_corpus import BAD_CRC, GOLDEN, PHYSICAL_CRC, REJECTIONS, scan
from conformance.test_variant import BAD_VARIANTS
from conformance.test_physical import PHYSICAL
from conformance.test_matrix import ENGINES
from conformance.test_pages import ROOT, CORPUS, PQR

SPEC = ROOT / ".cache/parquet-format"
THRIFT = "src/main/thrift/parquet.thrift"
FEATURES = expand_evidence(tomllib.loads((ROOT / "conformance/features.toml").read_text()))
SCHEMA_ONLY = ("LogicalType.", "ConvertedType.", "TimeType.", "TimeUnit.", "TimestampType.",
               "DecimalType.", "IntType.", "VariantType.", "GeometryType.", "GeographyType.",
               "EdgeInterpolationAlgorithm.", "SchemaElement.")


class Results(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = {}

    def addSuccess(self, test):
        super().addSuccess(test)
        module, _, name = test.id().rsplit(".", 2)
        if name in self.passed:
            raise ValueError(f"ambiguous test ID: {name}")
        self.passed[name] = module.replace(".", "/") + ".py"


def features(passed):
    groups = inventory((SPEC / THRIFT).read_text())
    selected = [f"{group}.{name}" for group in FEATURES["groups"] for name in groups[group][1]]
    selected += FEATURES["metadata"]
    all_members = {f"{group}.{name}": kind for group, (kind, names) in groups.items() for name in names}
    unknown = set(selected) - all_members.keys()
    if unknown:
        raise ValueError(f"unknown Thrift fields: {unknown}")
    # Keep the original catalog order, then include every unselected member.
    items = selected + [key for key in all_members if key not in selected]
    rows = []
    if len(items) != len(set(items)):
        raise ValueError("duplicate feature")
    for direction in ("read", "write"):
        missing = FEATURES[direction].keys() - set(selected)
        if missing:
            raise ValueError(f"unknown features: {missing}")
    for key in items:
        cols = []
        for direction in ("read", "write"):
            test = FEATURES[direction].get(key)
            scope = "schema only · " if key.startswith(SCHEMA_ONLY) else ""
            if key == "ColumnChunk.file_path":
                scope = "summary only · "
            cols.append(f"[{scope}{test}](../{passed[test]})" if test else "—")
        rows.append(f"| `{key}` | {all_members[key]} | {cols[0]} | {cols[1]} |")
    rev = revision(SPEC)
    return f"""# Feature evidence

Reference [parquet-format 2.14.0](https://github.com/apache/parquet-format/blob/{rev}/{THRIFT}).
The inventory includes every member of {len(groups)} Thrift declarations.
Of {len(items)} enum values, union arms and struct fields, {len(FEATURES['read'])} have linked read tests
and {len(FEATURES['write'])} have linked write tests. Each link covers the **tested subset** only.
An empty marker struct contributes no fields. Counts include legacy features and
do not measure a percentage of the full standard. See [scope](../README.md).

[features.toml](../conformance/features.toml) maps each member to passing tests.
[Selected format behaviors](behavior.md) lists examples from the prose chapters separately.
RLE examples include hybrid repetition and definition levels. Deprecated V1
BIT_PACKED writes are checked against parquet-java. PyArrow 23 returns different
values for the nested legacy fixture. Annotation links
cover schema parsing, physical-type checks and preservation during rewrite.
They do not establish logical value conversion, validation of individual
values, all container layouts, or all combinations.
INDEX_PAGE evidence covers an opaque envelope, root offset and CRC. Thrift
leaves its payload unspecified. It does not establish page index lookup.
Encryption entries exercise encrypted V1 pages. [Additional tests](../conformance/test_crypto.py)
cover signed footers and indexed PyArrow V2. The [auxiliary module tests](../conformance/test_crypto_aux.py)
check page indexes, Bloom headers and bitsets with parquet-java in both
directions and reject damaged modules. See [provider requirements and limits](../README.md#modular-encryption).
The [IDL checks](../conformance/test_idl.py) parse wire fields independently.
Some read links check the resulting values after decoding. Property rewrites
copy supported statistics and sorting metadata from trusted row groups.
The V2 integer writer emits ColumnIndex statistics. The [compact index tests](../conformance/test_compact_index.py)
check mixed INT64 columns, all-null pages and Bloom filters after dictionary
fallback. DuckDB probes the nullable column and arrow-rs checks the required column.
The [indexed LIST tests](../conformance/test_list.py)
check signed bounds, page locations and level histograms against source rows,
including mixed dictionary and PLAIN pages. The physical V2
rewriter offers either inline statistics or indexes. The latter test checks
single-page chunks, byte-array lengths, NaN counts and missing bounds.
The [scan tests](../conformance/test_scan.py) check signed and unsigned
integers, temporal values and integer-backed decimals, skipped CRCs and
Bloom false positives. The [physical scan tests](../conformance/test_scan_physical.py)
check binary and decimal comparisons, numeric floating-point ranges, signed
zeros, all 65,536 binary16 patterns, bit-exact NaN selection and row positions
in nullable structs. They also cover BOOLEAN and signed INT96 ordering.
The [repeated scans](../conformance/test_scan_repeated.py) check nested
LIST and MAP values, level histograms and original file row numbers.
The [UINT64 comparison](../conformance/test_scan_bench.py) for required
columns and nullable LIST elements checks decoded and skipped page counts and exact rows against typed arrow-rs.
Pruning assumes truthful metadata.
File paths are tested only in conventional multi-file summaries. The reader
does not fetch external data. No entry proves complete behavioral coverage.

| Member | Declaration | Reader evidence | Writer evidence |
|---|---|---|---|
""" + "\n".join(rows) + "\n"


def revision(path):
    return subprocess.check_output(["git", "-C", path, "rev-parse", "HEAD"], text=True).strip()


def compatibility():
    results = scan()
    rewrites = scan(True)
    encrypted = {p.relative_to(CORPUS).as_posix() for p in ENCRYPTED_FILES}
    checked = GOLDEN | PHYSICAL | COMPATIBLE | encrypted | {"data/large_string_map.brotli.parquet"}
    categories = [checked, BAD_VARIANTS, {BAD_CRC, PHYSICAL_CRC}, set(REJECTIONS)]
    if set().union(*categories) != results.keys() or sum(map(len, categories)) != len(results):
        raise ValueError("each fixture needs exactly one physical value or rejection check")
    matrix = ["| Writer ↓ / Reader → | " + " | ".join(ENGINES) + " |",
              "|---|" + "---|" * len(ENGINES)]
    for name in ENGINES:
        matrix.append(f"| {name} |" + " pass |" * len(ENGINES))
    matrix += ["", "## Apache corpus", "",
               f"[Pinned corpus](https://github.com/apache/parquet-testing/tree/{revision(CORPUS)}). "
               f"Scanned {len(results)} .parquet and .parquet.encrypted files.",
               f"{len(checked)} distinct files have passing value checks, excluding invalid binary Variant payloads.",
               f"Both keyless APIs scan all files. The default physical rewrite accounts for {len(PHYSICAL)} checks.",
               f"The [provider tests](../conformance/test_crypto.py) compare {len(encrypted)} encrypted files",
               "with parquet-java, including the external key fixture. These use public test keys.",
               "The comparison checks every leaf value and repetition count, including binary and float bits.",
               f"The [opt-in compatibility checks](../conformance/test_compatible.py) cover {len(COMPATIBLE)} more files.",
               "These verify INT32 bytes under an invalid UUID label, 96-bit physical timestamp values",
               "and a zero file count with six rows in its group. The strict reader still rejects these files.",
               "The [large map check](../conformance/test_physical.py) raises the physical reader limits",
               "and checks all bytes and levels using lossless runs. It does not rewrite the 2 GiB column.",
               "For incorrect_map_schema, copies of both footers omit MAP group labels so PyArrow can",
               "compare the stored optional keys and values. This does not validate the input MAP schema.",
               "The zero-bit dictionary fixture ARROW-GH-43605 is compared against PyArrow.",
               "For FILE and FINITE_VECTOR, the [annotation tests](../conformance/test_annotations.py) check",
               "the tags and compare values as structs or lists in copies with the new logical tags removed.",
               "The [shredding tests](../conformance/test_shredding.py) reconstruct 124 Variant files in strict mode",
               "and seven more in opt-in recovery. Six expected errors fail both modes. Together the readable files",
               "match all 137 Apache binary reference records and one absent Parquet group. The strict cases",
               "also round-trip through the unshredded writer with byte comparisons via PyArrow.",
               "The [typed Variant writer](../conformance/test_shred_writer.py) also re-shreds the 124 strict cases.",
               "PyArrow reads every output and independently compares typed columns on 34 scalar cases.",
               "Another 14 negative fixtures have byte-for-byte checks of both binary columns after rewrite.",
               "The [Variant validator](../conformance/test_variant.py) accepts 137 binary reference",
               "records and rejects all 14 invalid metadata/value pairs extracted from unannotated binary columns.",
               "Both APIs have explicit corrupt-page CRC rejection checks.",
               f"Both bad CRC files and {len(REJECTIONS)} other malformed files have pinned physical rejection tests.",
               "A pinned error records the observed failure path. It may precede the reported upstream defect.",
               "Rejection alone does not establish correct error handling for a format feature.", "",
               "| File | Integer API | Physical rewrite |", "|---|---|---|"]
    for name, observed in results.items():
        label = "values checked" if name in GOLDEN else (
            "CRC rejection checked" if name == BAD_CRC else f"rejected — {observed}")
        if name in encrypted:
            physical = "keyless rejection, values checked with provider"
        elif name in COMPATIBLE:
            physical = "strict rejection, values checked with compatibility reader"
        elif name in PHYSICAL:
            physical = "values checked"
        elif name == "data/large_string_map.brotli.parquet":
            physical = "default limit exceeded, values checked with raised limits"
        elif name in BAD_VARIANTS:
            physical = "binary values checked, Variant validator rejected payload"
        elif name in (BAD_CRC, PHYSICAL_CRC):
            physical = "CRC rejection checked"
        else:
            physical = f"rejection checked — {rewrites[name]}"
        matrix.append(f"| `{name}` | {label} | {physical} |")
    return """# Compatibility

The [matrix test](../conformance/test_matrix.py) exchanges two columns of 257
signed INT64 values including extrema and zero. All five writers use PLAIN
and no compression. DuckDB emits optional columns with all values present.
These cells reflect this fixture only.

""" + "\n".join(matrix) + "\n"


def verification():
    items = FEATURES["proof"]
    checked = 0
    rows = []
    for claim, symbol in items.items():
        status = "open"
        if symbol:
            module, name = symbol.split(".")
            src = Path("parquet/src") / (module + ".rt")
            text = src.read_text()
            if not re.search(rf"#\[total\]\npub fn {name}\([^\n]*\n +ensures ", text):
                raise ValueError(f"missing total contract: {symbol}")
            checked += 1
            status = f"[{symbol}](../{src})"
        rows.append(f"| {claim} | {status} |")
    return f"""# Native verification

{checked} of {len(items)} tracked functional obligations have total contracts checked
by the native Rattle build. Open items are a roadmap. This inventory is not
a proof of Parquet conformance. Only the native [check](../check.sh) runs
Bazel and AnTT. Hosted portable coverage cannot certify proofs.

| Obligation | Contract |
|---|---|
""" + "\n".join(rows) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args()
    if args.update and ("PQR" in os.environ or PQR != ROOT / "bazel-bin/cli/pqrt"):
        parser.error("update reports with the native reader")
    suite = unittest.defaultTestLoader.discover("conformance", top_level_dir=".")
    result = unittest.TextTestRunner(resultclass=Results, verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit("a required check failed or was skipped")
    for name, report in [("coverage", features(result.passed)), ("compatibility", compatibility()),
                         ("behavior", behavior(SPEC, revision(SPEC), result.passed)),
                         ("requirements", requirements(SPEC, revision(SPEC), result.passed)),
                         ("verification", verification()), ("performance", performance())]:
        path = ROOT / f"reports/{name}.md"
        if args.update:
            path.write_text(report)
        elif not path.exists() or path.read_text() != report:
            raise SystemExit(f"{path.name} is stale. Review ./check.sh --update and the diff.")


if __name__ == "__main__":
    main()
