"""Floating-point and binary columns through the physical V2 and typed column APIs."""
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
from conformance.idl import check_page_encodings, footer, level_stream, parse, spec
from perf import binary
from perf.compare import PROFILES, SETTINGS

ROWS = 262144
PAGE = 8192
TYPES = {"FLOAT": (pa.float32(), "f", 4), "DOUBLE": (pa.float64(), "d", 5)}
CASES = tuple(itertools.product(TYPES, ("random", "periodic"), ("plain", "split"), ("none", "snappy")))
ENGINES = ("rattle", "typed")
OPS = ("read", "write")
REPS = bench.WARMUP + bench.SAMPLES
HEADER = ["type", "input", "encoding", "codec", "rows", "cpu", "processor", "profile", "engine",
          "command", "file_bytes", "compressed", "round",
          *(f"warmup_{i}_ns" for i in range(bench.WARMUP)),
          *(f"sample_{i}_ns" for i in range(bench.SAMPLES))]


def header(nullable):
    return ["page_rows", *HEADER] if nullable else HEADER


def command(profile, op, nullable=False, blobs=False):
    prefix = "binary-" if blobs else "fp-nullable-" if nullable else "fp-"
    return prefix + ("reuse-" if profile == "reuse" else "") + op


def seed(path, kind, shape, rows, nullable=False):
    levels = b""
    if nullable:
        rng = random.Random(958)
        levels = bytes(rng.randrange(5) != 0 for _ in range(rows))
        rows = sum(levels)
    typ, fmt, _ = TYPES[kind]
    width = struct.calcsize(fmt)
    if shape == "random":
        # Keep NaN payloads, subnormals and signed zeros as uninterpreted bits.
        data = random.Random(381).randbytes(rows * width)
    else:
        pattern = b"".join(struct.pack("<"+fmt, (i-128)/2) for i in range(256))
        data = (pattern * ((rows+255)//256))[:rows*width]
    array = pa.Array.from_buffers(typ, rows, [None, pa.py_buffer(data)])
    if nullable:
        ids = iter(range(rows))
        array = array.take(pa.array([next(ids) if bit else None for bit in levels], type=pa.int32()))
    schema = pa.schema([pa.field("x", typ, nullable=nullable)])
    pq.write_table(pa.Table.from_arrays([array], schema=schema), path, use_dictionary=False,
                   compression="none", write_statistics=False)
    return levels + data


def layout(path, case, rows, expected, page_rows=None):
    nullable = page_rows is not None
    limit = page_rows if nullable else rows
    levels, dense = (expected[:rows], expected[rows:]) if nullable else (b"", expected)
    kind, shape, enc, codec = case
    data = path.read_bytes()
    meta = footer(data)
    root, field = meta.schema
    group, = meta.row_groups
    chunk, = group.columns
    col = chunk.meta_data
    blob = kind in binary.TYPES
    typ, fmt, tag = (binary.TYPES if blob else TYPES)[kind]
    if (tag == 7 and field.type_length != 16) or (blob and case not in binary.CASES + binary.MIXED):
        raise ValueError("wrong binary layout")
    if (meta.num_rows, group.num_rows, col.num_values) != (rows,)*3 or (
            root.num_children, field.name, field.type, field.repetition_type, col.path_in_schema,
            col.type, col.codec, col.data_page_offset) != (1, "x", tag, int(nullable), ["x"], tag, int(codec == "snappy"), 4):
        raise ValueError("wrong physical schema or shape")
    if any(v is not None for v in (col.dictionary_page_offset, col.statistics, chunk.offset_index_offset,
                                    chunk.column_index_offset, col.bloom_filter_offset)):
        raise ValueError("unexpected dictionary, statistics or auxiliary structures")
    width = struct.calcsize(fmt) if fmt else 0
    code = {"plain": 0, "split": 9, "length": 6}[enc]
    observed = []
    pos, cursor, total, compressed = 4, 0, 0, 0
    for start in range(0, rows, limit):
        count = min(limit, rows-start)
        valid = levels[start:start+count]
        present = sum(valid) if nullable else count
        h, n = parse(spec.PageHeader, data[pos:pos+256])
        p = h.data_page_header_v2
        if h.type != 3 or h.crc is not None or p is None or (
                p.num_rows, p.num_values, p.num_nulls, p.encoding, p.repetition_levels_byte_length,
                p.statistics) != (count, count, count-present, code, 0, None):
            raise ValueError("wrong physical V2 header")
        observed.append((3, code))
        size = h.compressed_page_size
        d = p.definition_levels_byte_length
        plain = present * width
        if tag == 6:
            plain, payload, lengths = binary.variable_page(dense, cursor, present)
        raw = h.uncompressed_page_size-d if code == 6 else plain
        if code == 6 and raw <= len(payload):
            raise ValueError("missing delta length stream")
        if not 0 <= d <= size or bool(d) != nullable or h.uncompressed_page_size != raw+d:
            raise ValueError("wrong physical level or value size")
        if nullable and level_stream(data[pos+n:pos+n+d], 1, count) != valid:
            raise ValueError("wrong physical definitions")
        body = data[pos+n+d:pos+n+size]
        if p.is_compressed is not False:
            if codec == "none":
                raise ValueError("compressed page without a codec")
            body = pa.Codec(codec).decompress(body, raw, asbytes=True)
            compressed += 1
        elif len(body) != raw or (shape == "periodic" and codec == "snappy" and count == limit):
            raise ValueError("unexpected raw page")
        values = dense[cursor:cursor+plain]
        if code == 6:
            if not body.endswith(payload):
                raise ValueError("wrong DELTA_LENGTH_BYTE_ARRAY payload")
            binary.check_lengths(body[:len(body)-len(payload)], lengths)
        elif body != (values if enc == "plain" else b"".join(values[i::width] for i in range(width))):
            raise ValueError("wrong value bytes or byte-stream order")
        pos += n+size
        total += n+raw+d
        cursor += plain
    check_page_encodings(col, observed)
    if (col.total_uncompressed_size, col.total_compressed_size, group.total_byte_size) != (total, pos-4, total) or (
            pos != len(data)-8-int.from_bytes(data[-8:-4], "little") or cursor != len(dense)):
        raise ValueError("unexpected page or chunk size")
    array = pq.ParquetFile(path).read().column(0).combine_chunks()
    if nullable and bytes(array.is_valid().to_pylist()) != levels:
        raise ValueError("PyArrow definition mismatch")
    actual = binary.dense(array.to_pylist(), True) if tag == 6 else array.drop_null().buffers()[1].to_pybytes()
    if array.type != typ or actual != dense:
        raise ValueError("PyArrow physical bit mismatch")
    return compressed


def configure(profile):
    retained = bench.ROOT / ".cache/pqrt-retained"
    bench.ENGINES["rattle"] = (retained if profile == "both-tuned" else bench.RT, "")
    for k, v in SETTINGS.items():
        if profile in ("both-tuned", "glibc-only"):
            os.environ[k] = v
        else:
            os.environ.pop(k, None)


def matrix(nullable, blobs, mixed=False):
    if blobs and not nullable:
        raise ValueError("binary matrix requires nullable pages")
    if mixed:
        if not blobs:
            raise ValueError("mixed distributions require binary columns")
        return binary.MIXED, binary.ROWS
    return (binary.CASES, binary.ROWS) if blobs else (CASES, ROWS)


def measure(path, cpu, nullable=False, blobs=False, mixed=False):
    cases, rows = matrix(nullable, blobs, mixed)
    extra = [PAGE] if nullable else []
    os.sched_setaffinity(0, {cpu})
    model = next(s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                 if s.startswith("model name"))
    with tempfile.TemporaryDirectory() as folder, path.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header(nullable))
        src, raw, result = (Path(folder)/s for s in ("seed", "values", "out"))
        files = {e: Path(folder)/e for e in ENGINES}
        for case in cases:
            print(*case, file=sys.stderr, flush=True)
            kind, shape, enc, codec = case
            configure("default")
            values = binary.seed(src, kind, shape, rows) if blobs else seed(src, kind, shape, rows, nullable)
            raw.write_bytes(values)
            flags = {}
            for engine, file in files.items():
                bench.invoke(engine, command("default", "write", nullable, blobs), src, file, 1, kind, enc, codec, *extra)
                flags[engine] = layout(file, case, rows, values, *extra)
                for reader in ENGINES:
                    bench.invoke(reader, command("default", "read", nullable, blobs), file, result, 1, kind)
                    bench.same(raw, result)
            for profile in PROFILES:
                configure(profile)
                for op in OPS:
                    cmd = command(profile, op, nullable, blobs)
                    for run in range(bench.ROUNDS):
                        for engine in ENGINES if run % 2 == 0 else ENGINES[::-1]:
                            producer = "typed" if op == "read" else engine
                            file = files[producer]
                            if op == "read":
                                times = bench.invoke(engine, cmd, file, result, REPS, kind)
                                bench.same(raw, result)
                            else:
                                times = bench.invoke(engine, cmd, src, result, REPS, kind, enc, codec, *extra)
                                bench.same(file, result)
                            writer.writerow([*extra, *case, rows, cpu, model, profile, engine, cmd, file.stat().st_size,
                                             flags[producer], run, *times])
            f.flush()


def load(path, nullable=False, blobs=False, mixed=False):
    cases, total_rows = matrix(nullable, blobs, mixed)
    pages = total_rows // PAGE if nullable else 1
    samples, sizes, cpus = {}, {}, set()
    with path.open(newline="") as f:
        records = csv.reader(f)
        if next(records, None) != header(nullable):
            raise ValueError("wrong physical sample header")
        for row in records:
            if nullable and int(row.pop(0)) != PAGE:
                raise ValueError("wrong physical page size")
            case = tuple(row[:4])
            rows, cpu, processor, profile, engine, cmd, size, compressed, run, *ns = row[4:]
            times = list(map(int, ns))
            key = case, profile, engine, cmd, int(run)
            if (key in samples or case not in cases or int(rows) != total_rows or len(times) != REPS
                    or min(times) <= 0 or int(cpu) < 0 or not processor):
                raise ValueError(f"invalid sample {key}")
            cpus.add((int(cpu), processor))
            file = case, "typed" if cmd.endswith("read") else engine
            desc = int(size), int(compressed)
            if (desc[0] <= 0 or not 0 <= desc[1] <= pages or sizes.setdefault(file, desc) != desc
                    or (case[3] == "none" and desc[1]) or (case[1] == "periodic" and case[3] == "snappy" and desc[1] != pages)):
                raise ValueError(f"inconsistent file properties {key}")
            samples[key] = times[bench.WARMUP:]
    expected = {(case, p, e, command(p, op, nullable, blobs), r) for case in cases for p in PROFILES
                for e in ENGINES for op in OPS for r in range(bench.ROUNDS)}
    if samples.keys() != expected or len(cpus) != 1:
        raise ValueError("expected every physical sample on one CPU")
    return samples, sizes, cpus.pop()


def report(path, revision, nullable=False, blobs=False, mixed=False):
    cases, rows = matrix(nullable, blobs, mixed)
    samples, sizes, (cpu, model) = load(path, nullable, blobs, mixed)
    archive = path.stem if blobs else "nullable-floats" if nullable else "floats"
    shape = (f"One optional column of {rows:,} rows, {PAGE:,} per V2 page and 20% null probability."
             if nullable else f"One required column of {rows:,} values in one V2 data page.")
    title = "binary" if blobs else "floating-point"
    inputs = [
        "Both readers use the same arrow-rs file. BYTE_ARRAY lengths cycle through 0 to 31 bytes.",
        "FIXED_LEN_BYTE_ARRAY values have 16 bytes. Periodic inputs repeat 256 random values.",
        "Readers return native results. parquet-rt owns dense bytes with length prefixes for variable values",
        "and byte levels. arrow-rs returns typed byte arrays and i16 levels. Conversion for checks is untimed.",
    ] if blobs else [
        "Both readers use the same arrow-rs file. Random inputs preserve arbitrary bit patterns.",
        "Periodic values cycle from −64 to 63.5 in steps of 0.5. The harness checks bitwise equality.",
    ]
    if mixed:
        inputs[:2] = [
            "Both readers use the same arrow-rs file. Prefix inputs share eight initial bytes.",
            "Skewed BYTE_ARRAY values mix short random strings and occasional 512 to 4,096 byte strings.",
            "Skewed 16-byte fixed values draw 90% from a pool of 32 and 10% from fresh random bytes.",
        ]
    lines = [
        ("# Nullable" if nullable else "# Physical") + f" V2 {title} I/O versus typed arrow-rs", "",
        f"[Driver](https://github.com/relationalproof/parquet-rt/tree/{revision}) · "
        f"[Raw nanoseconds](../results/{archive}.csv) · [Reproduction](../perf/README.md)", "",
        f"{model}, CPU {cpu}. {shape}",
        "Both writers omit CRCs, statistics, dictionaries and indexes. Seed decoding is outside the timer.",
        *inputs,
        f"Ratios divide the arrow-rs median by the parquet-rt median across {bench.ROUNDS} processes",
        f"with {bench.WARMUP} warmups and {bench.SAMPLES} timed calls each. Above 1 favors parquet-rt.", "",
        "| Input | Operation | Default | Reuse | Both tuned | glibc only |",
        "|---|---|---:|---:|---:|---:|",
    ]
    wins = stable = 0
    ratios, close, times = {}, [], []
    for case in cases:
        name = " ".join(case)
        for op in OPS:
            cells = []
            for profile in PROFILES:
                cmd = command(profile, op, nullable, blobs)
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
    count = len(cases)*len(PROFILES)*len(OPS)
    lines.extend(["", f"parquet-rt led in **{wins}/{count}** pooled cells and in every round for **{stable}/{count}** cells.",
                  "The strict check requires every pooled ratio to exceed 1.", "",
                  "## Ratios by operation and allocation policy", "",
                  "| Operation | Profile | Pooled wins | Median | Minimum |", "|---|---|---:|---:|---:|"])
    for op in OPS:
        for profile in (*PROFILES, "all"):
            values = ratios[op, profile] if profile != "all" else [v for p in PROFILES for v in ratios[op, p]]
            lines.append(f"| {op} | {profile} | {sum(v>1 for v in values)}/{len(values)} | "
                         f"{median(values):.3f}× | {min(values):.3f}× |")
    label = "compressed pages" if nullable else "compressed"
    lines.extend(["", "## Default median time in microseconds", "",
                  "| Input | Operation | parquet-rt | arrow-rs |", "|---|---|---:|---:|", *times,
                  "", "## File size and actual compression", "",
                  f"| Input | parquet-rt bytes | arrow-rs bytes | parquet-rt {label} | arrow-rs {label} |",
                  "|---|---:|---:|---|---|"])
    for case in cases:
        (a, x), (b, y) = [sizes[case, e] for e in ENGINES]
        lines.append(f"| {' '.join(case)} | {a:,} | {b:,} | {x if nullable else bool(x)} | {y if nullable else bool(y)} |")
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
    parser.add_argument("--nullable", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--binary", action="store_true")
    group.add_argument("--binary-mixed", action="store_true")
    args = parser.parse_args()
    blobs = args.binary or args.binary_mixed
    nullable = args.nullable or blobs
    if args.measure:
        measure(args.path, args.cpu, nullable, blobs, args.binary_mixed)
    text, losses = report(args.path, args.revision, nullable, blobs, args.binary_mixed)
    print(text, end="")
    sys.exit(int(args.strict and losses > 0))
