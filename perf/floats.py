"""Required FLOAT and DOUBLE through the physical V2 and typed column APIs."""
import argparse
import csv
import itertools
import os
from pathlib import Path
import random
from statistics import median
import struct
import sys
import tempfile

import pyarrow as pa
import pyarrow.parquet as pq

import bench
from conformance.idl import check_page_encodings, footer, parse, spec
from perf.compare import PROFILES, SETTINGS

ROWS = 262144
TYPES = {"FLOAT": (pa.float32(), "f", 4), "DOUBLE": (pa.float64(), "d", 5)}
CASES = tuple(itertools.product(TYPES, ("random", "periodic"), ("plain", "split"), ("none", "snappy")))
ENGINES = ("rattle", "typed")
OPS = ("read", "write")
REPS = bench.WARMUP + bench.SAMPLES
HEADER = ["type", "input", "encoding", "codec", "rows", "cpu", "processor", "profile", "engine",
          "command", "file_bytes", "compressed", "round",
          *(f"warmup_{i}_ns" for i in range(bench.WARMUP)),
          *(f"sample_{i}_ns" for i in range(bench.SAMPLES))]


def command(profile, op):
    return ("fp-reuse-" if profile == "reuse" else "fp-") + op


def seed(path, kind, shape, rows):
    typ, fmt, _ = TYPES[kind]
    width = struct.calcsize(fmt)
    if shape == "random":
        # Keep NaN payloads, subnormals and signed zeros as uninterpreted bits.
        data = random.Random(381).randbytes(rows * width)
    else:
        pattern = b"".join(struct.pack("<"+fmt, (i-128)/2) for i in range(256))
        data = (pattern * ((rows+255)//256))[:rows*width]
    array = pa.Array.from_buffers(typ, rows, [None, pa.py_buffer(data)])
    schema = pa.schema([pa.field("x", typ, nullable=False)])
    pq.write_table(pa.Table.from_arrays([array], schema=schema), path, use_dictionary=False,
                   compression="none", write_statistics=False)
    return data


def layout(path, case, rows, expected):
    kind, shape, enc, codec = case
    data = path.read_bytes()
    meta = footer(data)
    root, field = meta.schema
    group, = meta.row_groups
    chunk, = group.columns
    col = chunk.meta_data
    typ, fmt, tag = TYPES[kind]
    if (meta.num_rows, group.num_rows, col.num_values) != (rows,)*3 or (
            root.num_children, field.name, field.type, field.repetition_type, col.path_in_schema,
            col.type, col.codec, col.data_page_offset) != (1, "x", tag, 0, ["x"], tag, int(codec == "snappy"), 4):
        raise ValueError("wrong floating-point schema or shape")
    if any(v is not None for v in (col.dictionary_page_offset, col.statistics, chunk.offset_index_offset,
                                    chunk.column_index_offset, col.bloom_filter_offset)):
        raise ValueError("unexpected dictionary, statistics or auxiliary structures")
    h, n = parse(spec.PageHeader, data[4:260])
    p = h.data_page_header_v2
    code = 0 if enc == "plain" else 9
    if h.type != 3 or h.crc is not None or p is None or (
            p.num_rows, p.num_values, p.num_nulls, p.encoding, p.definition_levels_byte_length,
            p.repetition_levels_byte_length, p.statistics) != (rows, rows, 0, code, 0, 0, None):
        raise ValueError("wrong floating-point V2 header")
    check_page_encodings(col, [(3, code)])
    raw = rows * struct.calcsize(fmt)
    size = h.compressed_page_size
    if (h.uncompressed_page_size, col.total_uncompressed_size, col.total_compressed_size,
            group.total_byte_size) != (raw, n+raw, n+size, n+raw) or (
            4+n+size != len(data)-8-int.from_bytes(data[-8:-4], "little")):
        raise ValueError("unexpected page or chunk size")
    compressed = p.is_compressed is not False
    if compressed:
        if codec == "none":
            raise ValueError("compressed page without a codec")
        body = pa.Codec(codec).decompress(data[4+n:4+n+size], raw, asbytes=True)
    else:
        if size != raw or (shape == "periodic" and codec == "snappy"):
            raise ValueError("unexpected raw page")
        body = data[4+n:4+n+size]
    width = struct.calcsize(fmt)
    if body != (expected if enc == "plain" else b"".join(expected[i::width] for i in range(width))):
        raise ValueError("wrong value bytes or byte-stream order")
    array = pq.ParquetFile(path).read().column(0).combine_chunks()
    if array.type != typ or array.null_count or array.buffers()[1].to_pybytes() != expected:
        raise ValueError("PyArrow floating-point bit mismatch")
    return int(compressed)


def configure(profile):
    retained = bench.ROOT / ".cache/pqrt-retained"
    bench.ENGINES["rattle"] = (retained if profile == "both-tuned" else bench.RT, "")
    for k, v in SETTINGS.items():
        if profile in ("both-tuned", "glibc-only"):
            os.environ[k] = v
        else:
            os.environ.pop(k, None)


def measure(path, cpu):
    os.sched_setaffinity(0, {cpu})
    model = next(s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                 if s.startswith("model name"))
    with tempfile.TemporaryDirectory() as folder, path.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(HEADER)
        src, raw, result = (Path(folder)/s for s in ("seed", "values", "out"))
        files = {e: Path(folder)/e for e in ENGINES}
        for case in CASES:
            print(*case, file=sys.stderr, flush=True)
            kind, shape, enc, codec = case
            configure("default")
            values = seed(src, kind, shape, ROWS)
            raw.write_bytes(values)
            flags = {}
            for engine, file in files.items():
                bench.invoke(engine, "fp-write", src, file, 1, kind, enc, codec)
                flags[engine] = layout(file, case, ROWS, values)
                for reader in ENGINES:
                    bench.invoke(reader, "fp-read", file, result, 1, kind)
                    bench.same(raw, result)
            for profile in PROFILES:
                configure(profile)
                for op in OPS:
                    cmd = command(profile, op)
                    for run in range(bench.ROUNDS):
                        for engine in ENGINES if run % 2 == 0 else ENGINES[::-1]:
                            producer = "typed" if op == "read" else engine
                            file = files[producer]
                            if op == "read":
                                times = bench.invoke(engine, cmd, file, result, REPS, kind)
                                bench.same(raw, result)
                            else:
                                times = bench.invoke(engine, cmd, src, result, REPS, kind, enc, codec)
                                bench.same(file, result)
                            writer.writerow([*case, ROWS, cpu, model, profile, engine, cmd, file.stat().st_size,
                                             flags[producer], run, *times])
            f.flush()


def load(path):
    samples, sizes, cpus = {}, {}, set()
    with path.open(newline="") as f:
        records = csv.reader(f)
        if next(records, None) != HEADER:
            raise ValueError("wrong floating-point sample header")
        for row in records:
            case = tuple(row[:4])
            rows, cpu, processor, profile, engine, cmd, size, compressed, run, *ns = row[4:]
            times = list(map(int, ns))
            key = case, profile, engine, cmd, int(run)
            if (key in samples or case not in CASES or int(rows) != ROWS or len(times) != REPS
                    or min(times) <= 0 or int(cpu) < 0 or not processor):
                raise ValueError(f"invalid sample {key}")
            cpus.add((int(cpu), processor))
            file = case, "typed" if cmd.endswith("read") else engine
            desc = int(size), int(compressed)
            if (desc[0] <= 0 or compressed not in ("0", "1") or sizes.setdefault(file, desc) != desc
                    or (case[3] == "none" and desc[1]) or (case[1] == "periodic" and case[3] == "snappy" and not desc[1])):
                raise ValueError(f"inconsistent file properties {key}")
            samples[key] = times[bench.WARMUP:]
    expected = {(case, p, e, command(p, op), r) for case in CASES for p in PROFILES
                for e in ENGINES for op in OPS for r in range(bench.ROUNDS)}
    if samples.keys() != expected or len(cpus) != 1:
        raise ValueError("expected every floating-point sample on one CPU")
    return samples, sizes, cpus.pop()


def report(path, revision):
    samples, sizes, (cpu, model) = load(path)
    lines = [
        "# Physical V2 floating-point I/O versus typed arrow-rs", "",
        f"[Driver](https://github.com/relationalproof/parquet-rt/tree/{revision}) · "
        "[Raw nanoseconds](../results/floats.csv) · [Reproduction](../perf/README.md)", "",
        f"{model}, CPU {cpu}. One required column of {ROWS:,} values in one V2 data page.",
        "Both writers omit CRCs, statistics, dictionaries and indexes. Seed decoding is outside the timer.",
        "Both readers use the same arrow-rs file. Random inputs preserve arbitrary bit patterns.",
        "Periodic values cycle from −64 to 63.5 in steps of 0.5. The harness checks bitwise equality.",
        f"Ratios divide the arrow-rs median by the parquet-rt median across {bench.ROUNDS} processes",
        f"with {bench.WARMUP} warmups and {bench.SAMPLES} timed calls each. Above 1 favors parquet-rt.", "",
        "| Input | Operation | Default | Reuse | Both tuned | glibc only |",
        "|---|---|---:|---:|---:|---:|",
    ]
    wins = stable = 0
    ratios, close, times = {}, [], []
    for case in CASES:
        name = " ".join(case)
        for op in OPS:
            cells = []
            for profile in PROFILES:
                cmd = command(profile, op)
                rt, rs = [[samples[case, profile, e, cmd, i] for i in range(bench.ROUNDS)] for e in ENGINES]
                a, b = [median(itertools.chain.from_iterable(s)) for s in (rt, rs)]
                rounds = [median(y)/median(x) for x, y in zip(rt, rs)]
                ratios.setdefault((op, profile), []).append(b/a)
                cells.append(f"{b/a:.3f}×")
                wins += b > a
                stable += min(rounds) > 1
                if b <= a or min(rounds) <= 1:
                    close.append(f"| {name} | {op} | {profile} | " + " | ".join(f"{r:.3f}×" for r in rounds) + " |")
                if profile == "default":
                    times.append(f"| {name} | {op} | {a/1000:.1f} | {b/1000:.1f} |")
            lines.append(f"| {name} | {op} | " + " | ".join(cells) + " |")
    count = len(CASES)*len(PROFILES)*len(OPS)
    lines.extend(["", f"parquet-rt led in **{wins}/{count}** pooled cells and in every round for **{stable}/{count}** cells.",
                  "The strict check requires every pooled ratio to exceed 1.", "",
                  "## Ratios by operation and allocation policy", "",
                  "| Operation | Profile | Pooled wins | Median | Minimum |", "|---|---|---:|---:|---:|"])
    for op in OPS:
        for profile in (*PROFILES, "all"):
            values = ratios[op, profile] if profile != "all" else [v for p in PROFILES for v in ratios[op, p]]
            lines.append(f"| {op} | {profile} | {sum(v>1 for v in values)}/{len(values)} | "
                         f"{median(values):.3f}× | {min(values):.3f}× |")
    lines.extend(["", "## Default median time in microseconds", "",
                  "| Input | Operation | parquet-rt | arrow-rs |", "|---|---|---:|---:|", *times,
                  "", "## File size and actual compression", "",
                  "| Input | parquet-rt bytes | arrow-rs bytes | parquet-rt compressed | arrow-rs compressed |",
                  "|---|---:|---:|---|---|"])
    for case in CASES:
        (a, x), (b, y) = [sizes[case, e] for e in ENGINES]
        lines.append(f"| {' '.join(case)} | {a:,} | {b:,} | {bool(x)} | {bool(y)} |")
    if close:
        labels = " | ".join(f"Round {i+1}" for i in range(bench.ROUNDS))
        lines.extend(["", "## Ties or losses in any round or overall", "",
                      f"| Input | Operation | Profile | {labels} |", "|---|---|---|" + "---:|"*bench.ROUNDS, *close])
    return "\n".join(lines)+"\n", count-wins


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("revision")
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--cpu", type=int, default=6)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if args.measure:
        measure(args.path, args.cpu)
    text, losses = report(args.path, args.revision)
    print(text, end="")
    sys.exit(int(args.strict and losses > 0))
