"""Measure compact INT64 columns against the arrow-rs typed reader and writer."""
import argparse
import csv
import os
from pathlib import Path
import random
import statistics
import sys
import tempfile

import pyarrow.parquet as pq

import bench
from conformance.test_flat import batch_transport, layout, transport
from conformance import test_list
from perf.compare import PROFILES, SETTINGS

ROWS, GROUP, PAGE = 262144, 65536, 8192
CASES = {
    "nullable": (True, "plain", "none"),
    "dictionary": (False, "dict", "none"),
    "periodic-snappy": (False, "plain", "snappy"),
    "random-snappy": (False, "plain", "snappy"),
    "nullable-dict-snappy": (True, "dict", "snappy"),
}
# A fixed number of logical cells and pages as the table width varies.
BATCHES = {
    f"{width} columns {label}": (True, enc, codec)
    for width in (2, 8, 32, 128)
    for label, enc, codec in (("PLAIN", "plain", "none"), ("dict Snappy", "dict", "snappy"))
}


LIST_LENGTHS = {"1–3 items": 2, "1–15 items": 8, "1–127 items": 64}
LISTS = {name: (True, "plain", "none") for name in LIST_LENGTHS}


LIST_CODECS = {
    f"{length} / {label}": (True, enc, codec)
    for length in LIST_LENGTHS
    for label, enc, codec in (("PLAIN", "plain", "none"), ("PLAIN Snappy", "plain", "snappy"),
                              ("dict", "dict", "none"), ("dict Snappy", "dict", "snappy"))
}


LIST_V2 = {
    f"{length} / {label}": (True, enc, "none")
    for length in LIST_LENGTHS
    for label, enc in (("V2 PLAIN", "plain"), ("V2 dict", "dict"), ("V2 split", "split"),
                       ("V2 delta random", "delta"), ("V2 delta increasing", "delta"))
}


def cases_for(batch, lists):
    if lists == "v2":
        return LIST_V2
    if lists == "codecs":
        return LIST_CODECS
    return LISTS if lists else BATCHES if batch else CASES


def dimensions(name):
    if name in LISTS or name in LIST_CODECS or name in LIST_V2:
        rows = ROWS // LIST_LENGTHS[name.partition(" / ")[0]]
        return 1, rows, rows // 4, rows // 4
    if name in BATCHES:
        width = int(name.split()[0])
        return width, ROWS // width, 2048, 512
    return 1, ROWS, GROUP, PAGE


ENGINES = ("rattle", "typed")
REPS = bench.WARMUP + bench.SAMPLES
HEADER = ["case", "optional", "encoding", "codec", "rows", "group_rows", "page_rows",
          "cpu", "processor", "profile", "engine", "command", "file_bytes", "round",
          *(f"warmup_{i}_ns" for i in range(bench.WARMUP)),
          *(f"sample_{i}_ns" for i in range(bench.SAMPLES))]


def fixture(name):
    if name in LIST_CODECS or name in LIST_V2:
        # Keep list boundaries and nulls byte-identical across all policies.
        source = fixture(name.partition(" / ")[0])
        if name.endswith("delta increasing"):
            total = 0
            for row in source:
                if row:
                    for i, v in enumerate(row):
                        if v is not None:
                            total += 1 + v % 16
                            row[i] = total
            return source
        cases = LIST_CODECS if name in LIST_CODECS else LIST_V2
        if cases[name][1] != "dict":
            return source
        return [[None if v is None else v % 64 - 32 for v in row] if row else row for row in source]
    if name in LISTS:
        rng = random.Random(75)
        length = LIST_LENGTHS[name]
        return [None if i % 17 == 0 else [] if i % 13 == 0 else
                [None if rng.random() < .2 else rng.randrange(-2**63, 2**63)
                 for _ in range(rng.randrange(1, 2*length))]
                for i in range(ROWS // length)]
    optional, enc, _ = (BATCHES if name in BATCHES else CASES)[name]
    rng = random.Random(14)
    values = []
    for i in range(ROWS):
        if optional and rng.random() < .2:
            values.append(None)
        elif enc == "dict":
            values.append(rng.randrange(64) - 32)
        elif name == "periodic-snappy":
            values.append(i % 256)
        else:
            values.append(rng.randrange(-2**63, 2**63))
    return values


def command(profile, op, batch=False, lists=False):
    if lists:
        if lists == "v2" and op == "write":
            op = "v2-nocrc-write"
        return ("list-reuse-" if profile == "reuse" else "list-") + op
    if batch:
        op = "batch-" + op
    return ("flat-reuse-" if profile == "reuse" else "flat-") + op


def header(batch):
    return ["columns", *HEADER] if batch else HEADER


def measure(cpu, path, batch=False, lists=False):
    cases = cases_for(batch, lists)
    os.sched_setaffinity(0, {cpu})
    model = next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                 if line.startswith("model name"))
    retained = bench.ROOT / ".cache/pqrt-retained"
    if not retained.is_file():
        raise SystemExit("run ./perf/build-retained.sh first")
    with tempfile.TemporaryDirectory() as tmp, path.open("w", newline="") as f:
        raw, result = Path(tmp) / "input", Path(tmp) / "result"
        files = {e: Path(tmp) / e for e in ENGINES}
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header(batch))
        for name, (optional, enc, codec) in cases.items():
            print(name, file=sys.stderr, flush=True)
            width, rows, group, page = dimensions(name)
            values = fixture(name)
            columns = [values[i:i+rows] for i in range(0, len(values), rows)]
            flags = [optional] * width
            if lists:
                raw.write_bytes(test_list.transport(values))
            else:
                raw.write_bytes(batch_transport(columns, flags) if batch else transport(values, optional))
            args = (group, page, enc, codec)
            for k in SETTINGS:
                os.environ.pop(k, None)
            bench.ENGINES["rattle"] = (bench.RT, "")
            for engine, dst in files.items():
                bench.invoke(engine, command("default", "write", batch, lists), raw, dst, 1, *args)
                if lists:
                    test_list.layout(dst.read_bytes(), values, *args, v2=lists == "v2")
                else:
                    layout(dst.read_bytes(), rows, flags, *args)
                if pq.ParquetFile(dst).read().to_pydict() != {f"c{i}": v for i, v in enumerate(columns)}:
                    raise ValueError("PyArrow mismatch")
                for reader in ENGINES:
                    bench.invoke(reader, command("default", "read", batch, lists), dst, result, 1)
                    bench.same(raw, result)
            for profile in PROFILES:
                for k, v in SETTINGS.items():
                    if profile in ("both-tuned", "glibc-only"):
                        os.environ[k] = v
                    else:
                        os.environ.pop(k, None)
                bench.ENGINES["rattle"] = (retained if profile == "both-tuned" else bench.RT, "")
                for op in ("read", "write"):
                    cmd = command(profile, op, batch, lists)
                    for run in range(bench.ROUNDS):
                        order = ENGINES if run % 2 == 0 else ENGINES[::-1]
                        for engine in order:
                            file = files["typed" if op == "read" else engine]
                            if op == "read":
                                times = bench.invoke(engine, cmd, file, result, REPS)
                                bench.same(raw, result)
                            else:
                                times = bench.invoke(engine, cmd, raw, result, REPS, *args)
                                bench.same(file, result)
                            writer.writerow(([width] if batch else []) + [name, int(optional), enc, codec, rows, group, page,
                                             cpu, model, profile, engine, cmd, file.stat().st_size, run, *times])
                f.flush()


def load(path, batch=False, lists=False):
    cases = cases_for(batch, lists)
    samples, sizes, cpus = {}, {}, set()
    with path.open() as f:
        records = csv.reader(f)
        if next(records, None) != header(batch):
            raise ValueError("wrong flat sample header")
        for row in records:
            width = int(row.pop(0)) if batch else 1
            name, opt, enc, codec, rows, group, page, cpu, model, profile, engine, cmd, size, run, *ns = row
            key = name, profile, engine, cmd, int(run)
            cpus.add((int(cpu), model))
            timings = list(map(int, ns))
            if (key in samples or name not in cases or (int(opt), enc, codec) != cases[name]
                    or (width, int(rows), int(group), int(page)) != dimensions(name)
                    or len(timings) != REPS or min(timings) <= 0):
                raise ValueError(f"invalid sample {key}")
            file = name, "typed" if cmd.endswith("read") else engine
            if int(size) <= 0 or sizes.setdefault(file, int(size)) != int(size):
                raise ValueError(f"inconsistent file size {key}")
            samples[key] = timings[bench.WARMUP:]
    expected = {(name, p, e, command(p, op, batch, lists), i) for name in cases for p in PROFILES
                for e in ENGINES for op in ("read", "write") for i in range(bench.ROUNDS)}
    if samples.keys() != expected or len(cpus) != 1 or min(cpus)[0] < 0 or not min(cpus)[1]:
        raise ValueError("expected a complete flat matrix on one CPU")
    return samples, sizes, cpus.pop()


def report(path, revision, batch=False, lists=False):
    samples, sizes, (cpu, model) = load(path, batch, lists)
    cases = cases_for(batch, lists)
    title = "Multi-column nullable" if batch else "Compact"
    archive = "nullable.csv" if batch else "flat.csv"
    shape = ("262,144 optional INT64 cells per file, 2,048 rows per group and 512 rows per V1 page"
             if batch else f"One V1 leaf, {ROWS:,} rows, {GROUP:,} rows per group and {PAGE:,} per page")
    representation = ["Both readers use the same arrow-rs file. Values are compact and optional columns",
                      "carry one i16 definition level per row. Both writers omit statistics, indexes and CRCs."]
    if lists:
        title, archive = "Nullable LIST of", "lists.csv"
        shape = "Four row groups per file and one uncompressed PLAIN V1 page per group"
        representation = [
            "Both readers use the same arrow-rs file. Both APIs use compact i64 values",
            "and i16 repetition and definition levels. Writers omit statistics, indexes and CRCs.",
            "Each range describes nonempty lists. The inputs also include null and empty lists",
            "and 20% null probability per element. Row counts are 131,072, 32,768 and 4,096.",
        ]
        if lists == "v2":
            title, archive = "V2 LIST of", "list-v2.csv"
            shape = "Four row groups per file and one uncompressed V2 data page per group"
            representation.extend([
                "The wire check requires V2 data pages without CRCs from both writers.",
                "PLAIN, split and random delta use identical signed INT64 values. Increasing delta",
                "uses steps of 1 to 16. Dictionary inputs have 64 keys. All share the same levels.",
            ])
        if lists == "codecs":
            title, archive = "PLAIN and dictionary LIST of", "list-codecs.csv"
            shape = "Four row groups per file and one V1 data page per group"
            representation.extend([
                "PLAIN values span signed INT64. Dictionary cases map the same values to 64 keys.",
                "List lengths, null positions and row group boundaries are identical across encodings.",
                "Snappy covers both level streams and the value stream in each data page.",
            ])
    lines = [
        f"# {title} INT64 versus typed arrow-rs", "",
        f"[Driver](https://github.com/relationalproof/parquet-rt/tree/{revision}) · "
        f"[Raw nanoseconds](../results/{archive}) · [Reproduction](../perf/README.md)", "",
        f"{model}. {shape} on CPU {cpu}.",
        *representation,
        "Each ratio is the arrow-rs median time divided by the parquet-rt median.",
        f"Each engine ran {bench.ROUNDS} processes per cell with {bench.WARMUP} warmups and "
        f"{bench.SAMPLES} timed calls each. Ratios above 1 favor parquet-rt.", "",
        "| Case | Operation | Default | Reuse | Both tuned | glibc only |",
        "|---|---|---:|---:|---:|---:|",
    ]
    wins = [0] * len(PROFILES)
    stable = 0
    timings = []
    close = []
    for name in cases:
        for op in ("read", "write"):
            cells = []
            for j, profile in enumerate(PROFILES):
                times = [[samples[name, profile, e, command(profile, op, batch, lists), i]
                          for i in range(bench.ROUNDS)] for e in ENGINES]
                rt, rs = [statistics.median(t for run in runs for t in run) for runs in times]
                wins[j] += rs > rt
                rounds = [statistics.median(b) / statistics.median(a) for a, b in zip(*times)]
                stable += min(rounds) > 1
                if profile == "default":
                    timings.append(f"| {name} | {op} | {rt/1000:.1f} | {rs/1000:.1f} |")
                if min(rounds) <= 1 or rs <= rt:
                    ratios = " | ".join(f"{ratio:.3f}×" for ratio in rounds)
                    close.append(f"| {name} | {op} | {profile} | {ratios} |")
                cells.append(f"{rs/rt:.3f}×")
            lines.append(f"| {name} | {op} | " + " | ".join(cells) + " |")
    total = 2 * len(cases) * len(PROFILES)
    lines.extend(["", f"parquet-rt led in **{sum(wins)}/{total}** pooled cells and in all "
                  f"rounds for **{stable}/{total}** cells. The strict check requires every pooled cell.",
                  "", "## Default median time in microseconds", "",
                  "| Case | Operation | parquet-rt | arrow-rs |", "|---|---|---:|---:|", *timings,
                  "", "## Output bytes", "",
                  "| Case | parquet-rt | arrow-rs |", "|---|---:|---:|"])
    for name in cases:
        lines.append(f"| {name} | {sizes[name, 'rattle']:,} | {sizes[name, 'typed']:,} |")
    if close:
        labels = " | ".join(f"Round {i+1}" for i in range(bench.ROUNDS))
        lines.extend(["", "## Cases with a tie or loss in at least one round or overall", "",
                      f"| Case | Operation | Profile | {labels} |",
                      "|---|---|---|" + "---:|" * bench.ROUNDS, *close])
    return "\n".join(lines) + "\n", total - sum(wins)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("revision")
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--cpu", type=int, default=6)
    parser.add_argument("--strict", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--lists", action="store_true", help="measure nullable lists of nullable integers")
    modes.add_argument("--list-v2", dest="lists", action="store_const", const="v2",
                       help="measure uncompressed V2 LIST encodings without page CRCs")
    modes.add_argument("--list-codecs", dest="lists", action="store_const", const="codecs",
                       help="measure PLAIN and dictionary lists with and without Snappy")
    modes.add_argument("--batch", action="store_true", help="measure 2 to 128 optional columns")
    args = parser.parse_args()
    if args.measure:
        measure(args.cpu, args.path, args.batch, args.lists)
    text, losses = report(args.path, args.revision, args.batch, args.lists)
    print(text, end="")
    sys.exit(int(args.strict and losses > 0))
