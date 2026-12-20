"""Identical indexed UINT64 range queries through both low-level readers."""
import argparse
import csv
from functools import lru_cache
from hashlib import sha256
import itertools
import os
from pathlib import Path
from statistics import median
import struct
import tempfile

import pyarrow as pa
import pyarrow.parquet as pq

import bench
from conformance.idl import exact, footer, parse, spec
from perf.compare import PROFILES
from perf.floats import ENGINES, REPS, configure

ROWS, GROUP, PAGE = 262144, 65536, 4096
MID = 1 << 63
RANGES = {"absent": (MID + ROWS, MID + ROWS + 1),
          "narrow": (MID - 2048, MID + 2047),
          "half": (MID - ROWS//2, MID + ROWS//2 - 1)}
FILES = tuple(itertools.product(("sorted", "permuted"), ("plain", "delta"), ("none", "snappy")))
LIST_FILES = tuple(("list-"+shape, enc, codec) for shape, enc, codec in FILES)
LIST_CASES = [(*file, query) for file in LIST_FILES for query in RANGES]
CASES = [(*file, query) for file in FILES for query in RANGES]
HEADER = ["input", "encoding", "codec", "query", "rows", "group_rows", "page_rows", "low", "high",
          "decoded", "skipped", "hits", "file_bytes", "sha256", "cpu", "processor", "profile", "engine",
          "command", "round", *(f"warmup_{i}_ns" for i in range(bench.WARMUP)),
          *(f"sample_{i}_ns" for i in range(bench.SAMPLES))]


def command(profile):
    return "uint-reuse-scan" if profile == "reuse" else "uint-scan"


@lru_cache(maxsize=4)
def values(shape):
    if shape.startswith("list-"):
        def row(i, v):
            return (None, [], [None], [v, None, v], [v], [v, v+1], [None, v], [v, v, None, v])[i % 8]
        return [row(i, v) for i, v in enumerate(values(shape[5:]))]
    # An odd multiplier permutes all positions modulo the power-of-two row count.
    step = {"sorted": 1, "permuted": 104729}[shape]
    return [MID - ROWS + 2*((i*step) % ROWS) for i in range(ROWS)]


def entries(shape, page, start):
    if shape.startswith("list-"):
        return ((i, v) for i, row in enumerate(page, start) for v in row or [] if v is not None)
    return enumerate(page, start)


@lru_cache(maxsize=12)
def expected(shape, query):
    low, high = RANGES[query]
    source = values(shape)
    rows = bytearray()
    decoded = 0
    for start in range(0, ROWS, PAGE):
        page = source[start:start+PAGE]
        dense = [v for _, v in entries(shape, page, start)]
        decoded += int(low <= max(dense) and high >= min(dense))
        for i, v in entries(shape, page, start):
            if low <= v <= high:
                rows.extend(struct.pack("<QQ", i, v))
    skipped = ROWS//PAGE - decoded
    return (decoded, skipped, len(rows)//16), struct.pack("<QQQ", 0, decoded, skipped) + rows


def fixture(path, case):
    shape, enc, codec = case
    repeated = shape.startswith("list-")
    typ = pa.list_(pa.uint64()) if repeated else pa.uint64()
    schema = pa.schema([pa.field("x", typ, nullable=repeated)])
    table = pa.Table.from_arrays([pa.array(values(shape), typ)], schema=schema)
    pq.write_table(table, path, use_dictionary=False, row_group_size=GROUP, write_batch_size=PAGE,
                   max_rows_per_page=PAGE, write_page_index=True, data_page_version="2.0",
                   store_schema=False, compression=codec,
                   column_encoding="PLAIN" if enc == "plain" else "DELTA_BINARY_PACKED")
    data = path.read_bytes()
    meta = footer(data)
    if (not pq.read_table(path).equals(table) or len(meta.row_groups) != ROWS//GROUP
            or not meta.column_orders or meta.column_orders[0].TYPE_ORDER is None):
        raise ValueError("wrong scan input")
    for g, group in enumerate(meta.row_groups):
        col, = group.columns
        def index(kind, name):
            start = getattr(col, name + "_offset")
            return exact(kind, data[start:start+getattr(col, name + "_length")])
        bounds = index(spec.ColumnIndex, "column_index")
        pages = index(spec.OffsetIndex, "offset_index").page_locations
        if (group.num_rows != GROUP or len(pages) != GROUP//PAGE or
                col.meta_data.codec != int(codec == "snappy") or col.meta_data.dictionary_page_offset is not None):
            raise ValueError("wrong scan chunk")
        for i, p in enumerate(pages):
            start = g*GROUP + i*PAGE
            page = [v for _, v in entries(shape, values(shape)[start:start+PAGE], start)]
            header, n = parse(spec.PageHeader, data[p.offset:p.offset+p.compressed_page_size])
            v2 = header.data_page_header_v2
            if (p.first_row_index != i*PAGE or header.crc is not None or header.type != 3
                    or n + header.compressed_page_size != p.compressed_page_size
                    or v2.num_rows != PAGE or v2.num_values != (PAGE*15//8 if repeated else PAGE)
                    or v2.num_nulls != v2.num_values - len(page) or v2.encoding != (0 if enc == "plain" else 5)
                    or bounds.min_values[i] != struct.pack("<Q", min(page))
                    or bounds.max_values[i] != struct.pack("<Q", max(page))):
                raise ValueError("wrong scan page")
    return len(data), sha256(data).hexdigest()


def measure(path, cpu, lists=False):
    os.sched_setaffinity(0, {cpu})
    model = next(s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                 if s.startswith("model name"))
    with tempfile.TemporaryDirectory() as folder, path.open("w", newline="") as f:
        src, out = Path(folder)/"source", Path(folder)/"hits"
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(HEADER)
        for file in LIST_FILES if lists else FILES:
            props = fixture(src, file)
            for query, bounds in RANGES.items():
                counts, oracle = expected(file[0], query)
                for profile in PROFILES:
                    configure(profile)
                    cmd = command(profile)
                    for r in range(bench.ROUNDS):
                        for engine in ENGINES if r % 2 == 0 else ENGINES[::-1]:
                            out.unlink(missing_ok=True)
                            times = bench.invoke(engine, cmd, src, out, REPS, *bounds)
                            if out.read_bytes() != oracle:
                                raise ValueError(f"wrong matches {engine} {file} {query}")
                            writer.writerow([*file, query, ROWS, GROUP, PAGE, *bounds, *counts,
                                             *props, cpu, model, profile, engine, cmd, r, *times])
            f.flush()


def load(path, lists=False):
    cases = LIST_CASES if lists else CASES
    samples, files, cpus = {}, {}, set()
    with path.open(newline="") as f:
        reader = csv.reader(f)
        if next(reader, None) != HEADER:
            raise ValueError("wrong scan header")
        for row in reader:
            case = tuple(row[:4])
            size, digest, cpu, model, profile, engine, cmd, r, *times = row[12:]
            key = case, profile, engine, int(r)
            times = list(map(int, times))
            if (case not in cases or key in samples or int(cpu) < 0 or not model
                    or len(times) != REPS or min(times) <= 0 or cmd != command(profile)):
                raise ValueError(f"invalid scan sample {key}")
            counts, _ = expected(case[0], case[3])
            if tuple(map(int, row[4:12])) != (ROWS, GROUP, PAGE, *RANGES[case[3]], *counts):
                raise ValueError(f"wrong scan layout or results {key}")
            props = int(size), digest
            if (int(size) <= 0 or len(digest) != 64 or len(bytes.fromhex(digest)) != 32
                    or files.setdefault(case[:3], props) != props):
                raise ValueError(f"inconsistent scan input {key}")
            samples[key] = times[bench.WARMUP:]
            cpus.add((int(cpu), model))
    if (samples.keys() != set(itertools.product(cases, PROFILES, ENGINES, range(bench.ROUNDS)))
            or len(cpus) != 1 or len(set(files.values())) != len(FILES)):
        raise ValueError("expected complete scan matrix on one CPU")
    return samples, files, cpus.pop()


def report(path, revision, lists=False):
    samples, _, (cpu, model) = load(path, lists)
    title = "LIST of UINT64" if lists else "UINT64"
    column = "nullable LIST of nullable UINT64" if lists else "required UINT64"
    anchor = "indexed-list-of-uint64-scans" if lists else "indexed-uint64-scans"
    lines = [f"# Indexed {title} scans versus typed arrow-rs", "",
             f"[Driver](https://github.com/relationalproof/parquet-rt/tree/{revision}) · "
             f"[Raw nanoseconds](../results/{path.name}) · [Method](../perf/README.md#{anchor})", "",
             f"{model}, CPU {cpu}. Both engines read the same PyArrow file, one {column} column,",
             f"{ROWS:,} rows in {ROWS//GROUP} groups with {PAGE:,} rows per V2 page.",
             "Each timed call parses the metadata and page indexes, skips excluded pages and returns",
             "row numbers and values. The reuse policy retains both output vectors in each engine.",
             f"Ratios divide arrow-rs time by parquet-rt time using pooled medians of {bench.ROUNDS} rounds",
             f"with {bench.WARMUP} warmups and {bench.SAMPLES} timed calls each. Above 1 favors parquet-rt.", "",
             "| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    ratios = {p: [] for p in PROFILES}
    exceptions = []
    for case in LIST_CASES if lists else CASES:
        (decoded, _, hits), _ = expected(case[0], case[3])
        info = " ".join(case[:3])
        cells = [info, case[3], str(decoded), f"{hits:,}"]
        for p in PROFILES:
            def ratio(rounds):
                rt, rs = (median(t for r in rounds for t in samples[case, p, e, r]) for e in ENGINES)
                return rs / rt
            pooled = ratio(range(bench.ROUNDS))
            rounds = [ratio([r]) for r in range(bench.ROUNDS)]
            ratios[p].append(pooled)
            cells.append(f"{pooled:.3f}×")
            if min(pooled, *rounds) <= 1:
                exceptions.append(f"| {info} | {case[3]} | {p} | " +
                                  " | ".join(f"{v:.3f}×" for v in [pooled, *rounds]) + " |")
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(["", "| Profile | Pooled leads | Median | Minimum |", "|---|---:|---:|---:|"])
    for p in (*PROFILES, "all"):
        vals = ratios[p] if p != "all" else list(itertools.chain.from_iterable(ratios.values()))
        wins = sum(x > 1 for x in vals)
        lines.append(f"| {p} | {wins}/{len(vals)} | {median(vals):.3f}× | {min(vals):.3f}× |")
    lines.extend(["", f"parquet-rt led in every round and overall for {len(vals)-len(exceptions)}/{len(vals)} comparisons."])
    if exceptions:
        lines.extend(["", "## Ties or losses overall or in any round", "",
                      "| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |",
                      "|---|---|---|---:|---:|---:|---:|", *exceptions])
    return "\n".join(lines) + "\n", len(vals)-wins


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("revision")
    parser.add_argument("--lists", action="store_true")
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if args.measure:
        measure(args.path, args.cpu, args.lists)
    text, losses = report(args.path, args.revision, args.lists)
    print(text, end="")
    raise SystemExit(int(args.strict and losses > 0))
