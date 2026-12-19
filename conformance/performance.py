"""Recompute the published timings from the archived native run."""
import csv
import statistics
from pathlib import Path

from bench import CASES, ENGINES, ROUNDS, SAMPLES, WARMUP


def performance():
    by_id = {}
    with Path("results/current.csv").open() as f:
        for row in csv.DictReader(f):
            key = (row["case"], row["operation"], row["engine"], int(row["round"]), int(row["iteration"]))
            shape = tuple(int(row[k]) for k in ("rows", "columns", "group_rows", "page_rows"))
            if key in by_id or CASES[row["case"]] != shape or int(row["ns"]) <= 0:
                raise ValueError(f"invalid benchmark sample: {key}")
            if int(row["warmup"]) != (key[-1] < WARMUP):
                raise ValueError(f"bad warmup flag: {key}")
            by_id[key] = int(row["ns"])
    rows = []
    for case in CASES:
        for op in ("read", "write"):
            med = {}
            for engine in ENGINES:
                samples = []
                for run in range(ROUNDS):
                    for i in range(WARMUP + SAMPLES):
                        ns = by_id.pop((case, op, engine, run, i))
                        if i >= WARMUP:
                            samples.append(ns)
                med[engine] = statistics.median(samples) / 1e6
            rows.append(f"| {case} | {op} | {med['rattle']:.4f} | {med['typed']:.4f} | "
                        f"{med['arrow']:.4f} | {med['typed']/med['rattle']:.2f}× |")
    if by_id:
        raise ValueError("unexpected benchmark samples")
    return """# Native benchmark snapshot

[Source revision](https://github.com/relationalproof/parquet-rt/tree/40d14e11304c915f05041656f9d2d147c010557a)
· [Raw samples](../results/current.csv) · [Method](../bench.py)

AMD Ryzen AI MAX+ 395, Linux x86-64, logical CPU 6, shared machine. Median
milliseconds over 36 measurements after warmup. All cases use required INT64,
PLAIN, uncompressed, in memory, with fresh output buffers. The final column
compares throughput with the typed arrow-rs API. The last case has four
columns, the other cases have one. The small-page case uses 1,024 rows per
page instead of 16,384.

These measurements include allocation. See the [earlier allocator experiment](../results/README.md)
for an example where changing glibc settings reversed the ranking.
Hosted CI checks the recorded samples and recomputes this table. To measure
the current checkout, run `./run.sh --cpu 6 --csv samples.csv`.

| Payload | Operation | Rattle | arrow-rs typed | RecordBatch | Rattle / typed |
|---|---|---:|---:|---:|---:|
""" + "\n".join(rows) + "\n"


if __name__ == "__main__":
    print(performance(), end="")
