"""Check byte-exact interoperability and compare in-process codec timings."""
import argparse
import csv
import filecmp
import os
import random
import statistics
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RT = ROOT / "bazel-bin/cli/pqrt"
RS = ROOT / "arrow/target/release/arrow-baseline"
ENGINES = {"rattle": (RT, ""), "typed": (RS, ""), "arrow": (RS, "arrow-")}
# rows per column, column count, row group rows, page rows
CASES = {
    "64KiB": (8192, 1, 131072, 16384),
    "8MiB": (1048576, 1, 131072, 16384),
    "8MiB-small-pages": (1048576, 1, 131072, 1024),
    "64MiB-single": (8388608, 1, 131072, 16384),
    "64MiB": (2097152, 4, 131072, 16384),
}
WARMUP = 6
ROUNDS = 3
SAMPLES = 12


def invoke(engine, operation, src, dst, repeats, *sizes):
    exe, prefix = ENGINES[engine]
    output = subprocess.check_output(
        [exe, prefix + operation, src, dst, str(repeats), *map(str, sizes)], text=True
    )
    times = [int(line) for line in output.splitlines()]
    if len(times) != repeats or min(times) <= 0:
        raise ValueError(f"invalid timings from {engine}: {times}")
    return times


def same(raw, decoded):
    if not filecmp.cmp(raw, decoded, shallow=False):
        raise ValueError(f"mismatch: {raw} vs {decoded}")


def fixture(path, rows, count):
    rng = random.Random(42)
    n = rows * count
    with path.open("wb") as f:
        for v in [-(2**63), 2**63 - 1, 0, -1, 1][:n]:
            f.write(struct.pack("<q", v))
        remaining = max(0, n - 5) * 8
        while remaining:
            size = min(remaining, 1 << 20)
            f.write(rng.randbytes(size))
            remaining -= size


def check_layout(path, shape):
    subprocess.run([RS, "check", path, *map(str, shape)], check=True)


def interop(folder, shape):
    raw = folder / "input.raw"
    fixture(raw, *shape[:2])
    for writer in ENGINES:
        path = folder / (writer + ".parquet")
        invoke(writer, "write", raw, path, 1, *shape[1:])
        check_layout(path, shape)
        for reader in ENGINES:
            result = folder / f"{writer}-{reader}.raw"
            invoke(reader, "read", path, result, 1)
            same(raw, result)
            result.unlink()
    print(f"PASS {shape} — all 9 writer/reader pairs", flush=True)


def operation(op, reuse, segmented, matrix):
    if segmented:
        return "seg-" + op
    if matrix and op == "read":
        op = "matrix-read"
    return "reuse-" + op if reuse else op


def bench(folder, name, shape, csv_out, cpu, reuse, typed_only=False, segmented=False, matrix=False):
    # All readers use the very same arrow-rs SerializedFileWriter file.
    raw = folder / "input.raw"
    source = folder / "typed.parquet"
    payload = raw.stat().st_size
    engines = ["rattle", "typed"] if reuse or typed_only else list(ENGINES)
    for op in ("read", "write"):
        command = operation(op, reuse, segmented, matrix)
        records = {engine: [] for engine in engines}
        for run in range(ROUNDS):
            shift = run % len(engines)
            for engine in engines[shift:] + engines[:shift]:
                result = folder / "result"
                reps = WARMUP + SAMPLES
                if op == "read":
                    times = invoke(engine, command, source, result, reps)
                    same(raw, result)
                    size = source.stat().st_size
                else:
                    times = invoke(engine, command, raw, result, reps, *shape[1:])
                    same(folder / (engine + ".parquet"), result)
                    size = result.stat().st_size
                result.unlink()
                for i, ns in enumerate(times):
                    csv_out.writerow([name, *shape, cpu, engine, command, size, run, i, int(i < WARMUP), ns])
                records[engine].extend(times[WARMUP:])
        median = {k: statistics.median(v) for k, v in records.items()}
        for engine, ns in median.items():
            q1, _, q3 = statistics.quantiles(records[engine], n=4)
            print(f"{name:17} {op:5} {engine:6} {ns/1e6:9.4f} ms  "
                  f"{payload * 1e9 / ns / 2**30:6.2f} GiB/s  "
                  f"IQR [{q1/1e6:.4f}, {q3/1e6:.4f}] ms", flush=True)
        ratios = [f"vs {k} {v/median['rattle']:.2f}x" for k, v in median.items() if k != "rattle"]
        print(f"  {command} Rattle throughput " + ", ".join(ratios), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--csv", type=Path, default=Path("samples.csv"))
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--reuse", action="store_true", help="reuse output buffers in Rattle and typed arrow-rs")
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        for shape in [(0, 2, 3, 2), (1, 1, 1, 1), (37, 16, 2, 1), (10007, 3, 4096, 1000)]:
            interop(folder, shape)
        if args.check_only:
            return
        with args.csv.open("w", newline="") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(["case", "rows", "columns", "group_rows", "page_rows", "cpu", "engine",
                          "operation", "file_bytes", "round", "iteration", "warmup", "ns"])
            for name, shape in CASES.items():
                interop(folder, shape)
                bench(folder, name, shape, out, args.cpu, args.reuse)
                f.flush()


if __name__ == "__main__":
    main()
