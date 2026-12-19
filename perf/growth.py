"""Separate Linux diagnostics for fresh output buffers, including slow samples."""
import argparse
import csv
from contextlib import redirect_stdout
import sys
import os
from pathlib import Path
import resource
import statistics
import tempfile

import bench
from perf.compare import SETTINGS

CASES = {key: shape for key, shape in bench.CASES.items() if key.startswith("64MiB")}
MODES = ("direct", "grow", "typed-glibc")
FIELDS = ["case", "op", "mode", "cpu", "round", "minor_faults", "system_us"] + [
    f"ns_{i}" for i in range(bench.WARMUP + bench.SAMPLES)]


def measure(cpu, path):
    os.sched_setaffinity(0, {cpu})
    with tempfile.TemporaryDirectory() as tmp, path.open("w", newline="") as f:
        folder = Path(tmp)
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        for case, shape in CASES.items():
            for key in SETTINGS:
                os.environ.pop(key, None)
            with redirect_stdout(sys.stderr):
                bench.interop(folder, shape)
            raw, source, result = [folder / name for name in ("input.raw", "typed.parquet", "out")]
            for op in ("read", "write"):
                for run in range(bench.ROUNDS):
                    for mode in MODES[run:] + MODES[:run]:
                        for key in SETTINGS:
                            os.environ.pop(key, None)
                        if mode == "typed-glibc":
                            os.environ.update(SETTINGS)
                        engine = "typed" if mode == "typed-glibc" else "rattle"
                        command = "grow-" + op if mode == "grow" else op
                        src, args = (source, ()) if op == "read" else (raw, shape[1:])
                        before = resource.getrusage(resource.RUSAGE_CHILDREN)
                        times = bench.invoke(engine, command, src, result, bench.WARMUP + bench.SAMPLES, *args)
                        after = resource.getrusage(resource.RUSAGE_CHILDREN)
                        bench.same(raw if op == "read" else folder / (engine + ".parquet"), result)
                        result.unlink()
                        writer.writerow([case, op, mode, cpu, run, after.ru_minflt - before.ru_minflt,
                                         round((after.ru_stime - before.ru_stime) * 1e6), *times])
                        f.flush()


def report(path, revision):
    samples = {}
    cpus = set()
    with path.open() as f:
        reader = csv.reader(f)
        if next(reader) != FIELDS:
            raise ValueError("unexpected diagnostics columns")
        for row in reader:
            key = *row[:3], int(row[4])
            cpus.add(int(row[3]))
            faults, us, *ns = map(int, row[5:])
            if (key in samples or len(row) != len(FIELDS) or min(ns) <= 0 or min(faults, us) < 0):
                raise ValueError(f"invalid diagnostics row {key}")
            samples[key] = faults, us, ns
    if len(cpus) != 1:
        raise ValueError("expected one CPU")
    lines = [
        "# Fresh contiguous buffer diagnostics", "",
        f"[Driver](https://github.com/relationalproof/parquet-rt/tree/{revision}) · "
        f"[Samples](../results/{path.name}) · [Method](../perf/README.md#fresh-output-diagnostics)", "",
        f"CPU {cpus.pop()}, uncompressed required INT64. Medians pool {bench.ROUNDS * bench.SAMPLES} "
        f"timings after {bench.WARMUP} warmups per process. Worst includes warmup. "
        "Throughput is relative to typed arrow-rs with tuned glibc. Both Rattle modes use the stock heap.", "",
        "Faults and system CPU are medians of **whole process** totals including input, warmup, "
        "allocation, output and teardown. They cannot be attributed to individual timed calls.", "",
        "| Case | Op | Mode | Median ms | Worst ms | Speed | Minor faults | System ms |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for case in CASES:
        for op in ("read", "write"):
            values = {}
            for mode in MODES:
                runs = []
                for run in range(bench.ROUNDS):
                    key = case, op, mode, run
                    if key not in samples:
                        raise ValueError(f"missing diagnostics row {key}")
                    runs.append(samples.pop(key))
                faults, us, ns = zip(*runs)
                median = statistics.median(t for row in ns for t in row[bench.WARMUP:])
                values[mode] = median, max(map(max, ns)), statistics.median(faults), statistics.median(us)
            for mode, (median, worst, faults, us) in values.items():
                ratio = values["typed-glibc"][0] / median
                lines.append(f"| {case} | {op} | {mode} | {median/1e6:.3f} | {worst/1e6:.3f} "
                             f"| {ratio:.3f}× | {faults:,} | {us/1000:.2f} |")
    if samples:
        raise ValueError("unexpected extra diagnostics rows")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    parser.add_argument("revision")
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    args = parser.parse_args()
    if args.measure:
        measure(args.cpu, args.csv)
    print(report(args.csv, args.revision), end="")
