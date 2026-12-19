"""Run a fixed matrix of allocator and buffer policies against typed arrow-rs."""
import argparse
import csv
import os
import statistics
import tempfile
from pathlib import Path

import bench

# Constant 8 MiB and 1,024 pages. Only the column and row-group counts vary.
WIDTHS = {f"{n} columns": (1048576 // n, n, 8192, 1024) for n in (2, 8, 32, 128)}
PROFILES = ("default", "reuse", "both-tuned", "glibc-only")
SETTINGS = {"MALLOC_MMAP_THRESHOLD_": "134217728", "MALLOC_TRIM_THRESHOLD_": "268435456"}
COLUMNS = ["profile", "case", "rows", "columns", "group_rows", "page_rows", "cpu", "engine",
           "operation", "file_bytes", "round", "iteration", "warmup", "ns"]


class Samples:
    def __init__(self, writer, profile, prefix):
        self.writer = writer
        self.profile = profile
        self.prefix = prefix

    def writerow(self, sample):
        row = [self.profile, *sample]
        if row[COLUMNS.index("engine")] == "rattle":
            row[COLUMNS.index("operation")] = self.prefix + row[COLUMNS.index("operation")]
        self.writer.writerow(row)


def policies(segmented):
    return [p for p in PROFILES if not (segmented and p == "reuse")]


def measure(cpu, path, segmented=False, growth=False, cases=bench.CASES, matrix=False):
    # Always call the same validation and timed paths as bench.py. Use distinct
    # processes so glibc receives its thresholds before the Rust runtime starts.
    os.sched_setaffinity(0, {cpu})
    retained = bench.ROOT / ".cache/pqrt-retained"
    if not retained.is_file():
        raise SystemExit("build both binaries with ./perf/build-retained.sh first")
    with tempfile.TemporaryDirectory() as tmp, path.open("w", newline="") as dst:
        folder = Path(tmp)
        writer = csv.writer(dst, lineterminator="\n")
        writer.writerow(COLUMNS)
        for name, shape in cases.items():
            for k in SETTINGS:
                os.environ.pop(k, None)
            bench.ENGINES["rattle"] = (bench.RT, "")
            bench.interop(folder, shape)
            for profile in policies(segmented):
                if profile in ("both-tuned", "glibc-only"):
                    os.environ.update(SETTINGS)
                binary = retained if profile == "both-tuned" else bench.RT
                prefix = "grow-" if growth and profile != "reuse" else ""
                bench.ENGINES["rattle"] = (binary, prefix)
                print(profile, flush=True)
                bench.bench(folder, name, shape, Samples(writer, profile, prefix), cpu,
                            profile == "reuse", typed_only=True, segmented=segmented, matrix=matrix)
                dst.flush()


def summary(path, segmented=False, round_id=None, growth=False, cases=bench.CASES, matrix=False):
    if round_id is not None and round_id not in range(bench.ROUNDS):
        raise ValueError("unknown measurement round")
    samples = {}
    cpus = set()
    sizes = {}
    with path.open() as f:
        for r in csv.DictReader(f):
            profile = r["profile"]
            key = profile, r["case"], r["engine"], r["operation"], int(r["round"]), int(r["iteration"])
            shape = tuple(int(r[k]) for k in COLUMNS[2:6])
            cpus.add(r["cpu"])
            # Every read uses the typed writer's file. Each writer must
            # reproduce its own output across profiles and iterations.
            writer = "typed" if r["operation"].endswith("read") else r["engine"]
            size = int(r["file_bytes"])
            if size <= 0 or sizes.setdefault((r["case"], writer), size) != size:
                raise ValueError(f"inconsistent file size: {key}")
            if (key in samples or int(r["ns"]) < 1 or shape != cases.get(r["case"])
                    or int(r["warmup"]) != (key[-1] < bench.WARMUP)):
                raise ValueError(f"invalid sample: {key}")
            samples[key] = int(r["ns"])
    if len(cpus) != 1:
        raise ValueError("expected one CPU")
    lines = ["| Case | Op | Default | Reuse | Both tuned | glibc only |", "|---|---|---:|---:|---:|---:|"]
    if segmented:
        lines = ["| Case | Op | Default | Both tuned | glibc only |", "|---|---|---:|---:|---:|"]
    misses = []
    for case in cases:
        for op in ("read", "write"):
            ratios = []
            for profile in policies(segmented):
                medians = {}
                command = bench.operation(op, profile == "reuse", segmented, matrix)
                for engine in ("rattle", "typed"):
                    op_name = "grow-" + op if growth and profile != "reuse" and engine == "rattle" else command
                    measured = []
                    for run in range(bench.ROUNDS):
                        for i in range(bench.WARMUP + bench.SAMPLES):
                            key = profile, case, engine, op_name, run, i
                            if key not in samples:
                                raise ValueError(f"missing sample: {key}")
                            ns = samples.pop(key)
                            if i >= bench.WARMUP and (round_id is None or run == round_id):
                                measured.append(ns)
                    medians[engine] = statistics.median(measured)
                ratio = medians["typed"] / medians["rattle"]
                ratios.append(f"{ratio:.3f}×")
                if ratio <= 1:
                    misses.append((case, op, profile))
            lines.append(f"| {case} | {op} | " + " | ".join(ratios) + " |")
    if samples:
        raise ValueError("unexpected extra samples")
    return "\n".join(lines) + "\n", misses


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--strict", action="store_true")
    layout = parser.add_mutually_exclusive_group()
    layout.add_argument("--growth", action="store_true",
                        help="use staged growth for fresh contiguous Rattle outputs")
    layout.add_argument("--segmented", action="store_true",
                        help="compare fresh owned segments in both drivers, without the reuse profile")
    layout.add_argument("--widths", action="store_true",
                        help="compare 2 to 128 columns at a fixed payload and page count")
    layout.add_argument("--matrix", action="store_true",
                        help="use one column-major output vector for both width readers")
    args = parser.parse_args()
    cases = WIDTHS if args.widths or args.matrix else bench.CASES
    if args.measure:
        measure(args.cpu, args.csv, args.segmented, args.growth, cases, args.matrix)
    report, misses = summary(args.csv, args.segmented, growth=args.growth, cases=cases, matrix=args.matrix)
    print(report, end="")
    if args.strict and misses:
        raise SystemExit(f"Rattle did not beat the typed baseline: {misses}")
