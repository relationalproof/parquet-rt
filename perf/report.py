"""Derive the published allocator report and stability checks from archived CSVs."""
import argparse
import csv
import statistics
from pathlib import Path

from bench import CASES, ROOT, ROUNDS, SAMPLES
from perf.compare import WIDTHS, policies, summary

FILES = (("allocator-matrix.csv", "Contiguous buffers"),
         ("growth-matrix.csv", "Contiguous buffers with staged growth"),
         ("segments.csv", "Owned segments"))


def latency(path):
    """Expose long calls that a median throughput comparison can hide."""
    samples = {}
    with path.open() as f:
        for row in csv.DictReader(f):
            if row["profile"] != "glibc-only" or not row["case"].startswith("64MiB"):
                continue
            key = row["case"], row["operation"].split("-")[-1], row["engine"]
            samples.setdefault(key, []).append((int(row["ns"]), row["warmup"] == "1"))
    rows = [
        "**64 MiB latency with only glibc tuned**", "",
        "Median and nearest-rank p95 exclude warmup. Worst includes warmup. All times in ms.", "",
        "| Case | Op | Engine | Median | p95 | Worst |",
        "|---|---|---|---:|---:|---:|",
    ]
    for (case, op, engine), calls in samples.items():
        times = sorted(t for t, warmup in calls if not warmup)
        p95 = times[(95 * len(times) + 99) // 100 - 1]
        worst = max(t for t, _ in calls)
        rows.append(f"| {case} | {op} | {engine} | {statistics.median(times)/1e6:.3f} "
                    f"| {p95/1e6:.3f} | {worst/1e6:.3f} |")
    return "\n".join(rows)


def section(path, title, segmented, growth=False, cases=CASES, matrix=False):
    table, misses = summary(path, segmented, growth=growth, cases=cases, matrix=matrix)
    groups = policies(segmented)
    per_profile = len(cases) * 2
    total = per_profile * len(groups)
    parts = [
        f"## {title}",
        f"Rattle leads in {total - len(misses)} of {total} comparisons. [Raw samples](../results/{path.name})",
    ]
    if growth:
        parts.append("Fresh Rattle calls use the opt-in growth policy. Reuse still uses caller-owned "
                     "buffers. This matrix is independent of the direct reservation gate. "
                     "See [faults and latency](growth.md) for a separate 64 MiB run.")
    if segmented:
        parts.append("Both drivers retain all owned segments. Joining is outside the timer. "
                     "The segmented API has no reuse mode and has a separate acceptance check.")
    parts.append(table.rstrip())
    rounds = [summary(path, segmented, run, growth, cases, matrix)[1] for run in range(ROUNDS)]
    labels = ["Profile", "Pooled"] + [f"Round {i + 1}" for i in range(ROUNDS)] + ["Every round"]
    rows = ["| " + " | ".join(labels) + " |", "|---|" + "---:|" * (len(labels) - 1)]
    any_loss = set().union(*rounds)
    for group in groups:
        wins = [per_profile - sum(p == group for _, _, p in failures)
                for failures in [misses, *rounds, any_loss]]
        rows.append("| " + group + " | " + " | ".join(f"{v}/{per_profile}" for v in wins) + " |")
    parts.append("\n".join(rows))
    if misses:
        parts.append("**Strict check failed**\n\n" + "\n".join(
            f"- {case} {op} ({profile})" for case, op, profile in misses))
    else:
        parts.append("**Strict check passed**")
    if not segmented and any(name.startswith("64MiB") for name in cases):
        parts.append(latency(path))
    return "\n\n".join(parts)


def widths(path, revision, cpu_model, matrix=False):
    with path.open() as f:
        cpus = {int(row["cpu"]) for row in csv.DictReader(f)}
    title = "Fixed payload and page count"
    if matrix:
        title = "One column-major read buffer"
    table = section(path, title, False, cases=WIDTHS, matrix=matrix)
    if matrix:
        table = ("Both readers append complete columns into one owned vector. Reuse retains "
                 "that vector. Writes use the same drivers as the [separate column comparison]"
                 "(widths.md) and are timed again.\n\n" + table)
    return f"""# Multi-column INT64 versus typed arrow-rs

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/{revision}) · [Procedure](../perf/README.md)

Shared {cpu_model}, CPU {cpus.pop()}. Each table contains 1,048,576 required INT64
values in 1,024 uncompressed V1 PLAIN pages. Row groups contain 8,192 rows.
As column count increases, row group count falls from 64 to 1. Each file
still contains 128 column chunks. Both readers use the same arrow-rs file.

Ratios are arrow-rs median time divided by parquet-rt median time. Above 1
favors parquet-rt. Each round uses 6 warmups and 12 measured calls. The strict
check requires a lead in every pooled cell. The last column of the second
table counts comparisons that also led in each individual round.

{table}
"""


def render(revision, cpu_model, folder=ROOT / "results"):
    cpus = set()
    parts = []
    for name, title in FILES:
        path = folder / name
        with path.open() as f:
            cpus.update(int(row["cpu"]) for row in csv.DictReader(f))
        parts.append(section(path, title, name == "segments.csv", name == "growth-matrix.csv"))
    if len(cpus) != 1:
        raise ValueError("all matrices must use the same CPU")
    return f"""# Native allocator comparison

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/{revision}) · [Procedure and heap tradeoffs](../perf/README.md)

Ratios are Rattle throughput divided by low-level arrow-rs throughput.
Above 1 is faster. Shared {cpu_model}, CPU {cpus.pop()}, uncompressed required
INT64 only. Default and reuse use the stock heap. Both tuned uses an isolated
Rattle heap overlay and tuned glibc. The last column tunes only glibc.

The strict check compares pooled medians using {ROUNDS * SAMPLES} measured iterations
per cell and engine. A tie or loss in any pooled cell fails that matrix.
The second table counts wins per round of {SAMPLES} samples and cases that won
in every round. These counts show variability and do not change acceptance.

""" + "\n\n".join(parts) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("revision")
    parser.add_argument("cpu_model")
    layout = parser.add_mutually_exclusive_group()
    layout.add_argument("--widths", type=Path)
    layout.add_argument("--matrix", type=Path)
    args = parser.parse_args()
    if args.matrix:
        print(widths(args.matrix, args.revision, args.cpu_model, matrix=True), end="")
    elif args.widths:
        print(widths(args.widths, args.revision, args.cpu_model), end="")
    else:
        print(render(args.revision, args.cpu_model), end="")
