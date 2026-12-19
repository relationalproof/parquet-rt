"""Derive the published allocator report and stability checks from both CSVs."""
import argparse
import csv
from pathlib import Path

from bench import CASES, ROOT, ROUNDS, SAMPLES
from perf.compare import policies, summary

FILES = (("allocator-matrix.csv", "Contiguous buffers"), ("segments.csv", "Owned segments"))


def section(path, title, segmented, growth=False):
    table, misses = summary(path, segmented, growth=growth)
    groups = policies(segmented)
    per_profile = len(CASES) * 2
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
    rounds = [summary(path, segmented, run, growth)[1] for run in range(ROUNDS)]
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
    return "\n\n".join(parts)


def render(revision, cpu_model, folder=ROOT / "results"):
    cpus = set()
    parts = []
    for name, title in FILES:
        path = folder / name
        with path.open() as f:
            cpus.update(int(row["cpu"]) for row in csv.DictReader(f))
        parts.append(section(path, title, name == "segments.csv"))
    if len(cpus) != 1:
        raise ValueError("both matrices must use the same CPU")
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
    args = parser.parse_args()
    print(render(args.revision, args.cpu_model), end="")
