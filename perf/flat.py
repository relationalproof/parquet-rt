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
FLAT_V2 = {
    f"{kind} {label} {codec}": (optional, enc, codec)
    for kind, optional in (("required", False), ("nullable", True))
    for label, enc in (("PLAIN random", "plain"), ("PLAIN periodic", "plain"),
                       ("dict random", "dict"), ("dict periodic", "dict"),
                       ("delta random", "delta"), ("delta increasing", "delta"),
                       ("split random", "split"), ("split periodic", "split"))
    for codec in ("none", "snappy")
}


FLAT_INDEXED = "flat-indexed"
INDEXED_COLUMNS = {
    f"{kind} indexed {label} {codec}": (optional, enc, codec)
    for kind, optional in (("required", 0), ("nullable", 1), ("mixed", -1))
    for label, enc in (("PLAIN random", "plain"), ("dict random", "dict"),
                       ("delta increasing", "delta"), ("split random", "split"))
    for codec in ("none", "snappy")
}


FALLBACK_GROUP = 16 * PAGE
FALLBACK = {
    f"{kind} {order} {codec}": (optional, "dict", codec)
    for kind, optional in (("required", False), ("nullable", True))
    for order in ("ordered", "random")
    for codec in ("none", "snappy")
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


# Pair the original V2 inputs with a compressible series for each encoding.
V2_SNAPPY = "v2-snappy"
V2_MODES = ("v2", V2_SNAPPY)
LIST_V2_SNAPPY = {
    name: (True, enc, "snappy") for name, (_, enc, _) in LIST_V2.items()
}
LIST_V2_SNAPPY.update({
    f"{length} / V2 {label} periodic": (True, enc, "snappy")
    for length in LIST_LENGTHS
    for label, enc in (("PLAIN", "plain"), ("dict", "dict"), ("split", "split"), ("delta", "delta"))
})


INDEXED = "list-indexed"
LIST_INDEXED = {
    f"{length} / indexed {label} {codec}": (True, enc, codec)
    for length in ("1–3 items", "1–127 items")
    for label, enc in (("PLAIN", "plain"), ("dict", "dict"), ("delta increasing", "delta"), ("split", "split"))
    for codec in ("none", "snappy")
}


MIXED_LIST = "list-fallback"
LIST_PAGE_ROWS = {"short": 4096, "medium": 1024, "long": 128}
LIST_FALLBACK = {
    f"{shape} {version} {order} {codec}": (True, "dict", codec)
    for shape in LIST_PAGE_ROWS
    for version in ("V1", "V2")
    for order in ("ordered", "random")
    for codec in ("none", "snappy")
}


def is_v2(lists, name):
    return name in FLAT_V2 or name in INDEXED_COLUMNS or lists == INDEXED or lists in V2_MODES or (lists == MIXED_LIST and " V2 " in name)


def mixed_lists(name):
    # Use the same 8,192 present values per page as the required flat
    # fallback fixture. Add nulls before cutting the stream into lists.
    order = name.split()[2]
    values = fixture(f"required {order} none")
    rows = LIST_PAGE_ROWS[name.split()[0]]
    rng = random.Random(203)
    result = []
    for start in range(0, len(values), PAGE):
        slots = PAGE + PAGE//4
        nulls = set(rng.sample(range(slots), slots-PAGE))
        source = iter(values[start:start+PAGE])
        elements = [None if i in nulls else next(source) for i in range(slots)]
        nonempty = sum(i % 17 != 0 and i % 13 != 0 for i in range(rows))
        cuts = sorted(rng.sample(range(1, slots), nonempty-1))
        ends = iter([*cuts, slots])
        first = 0
        for i in range(rows):
            if i % 17 == 0:
                result.append(None)
            elif i % 13 == 0:
                result.append([])
            else:
                end = next(ends)
                result.append(elements[first:end])
                first = end
    return result


def cases_for(batch, lists, fallback=False, flat_v2=False):
    if flat_v2 == FLAT_INDEXED:
        return INDEXED_COLUMNS
    if flat_v2:
        return FLAT_V2
    if fallback:
        return FALLBACK
    if lists == INDEXED:
        return LIST_INDEXED
    if lists == MIXED_LIST:
        return LIST_FALLBACK
    if lists == V2_SNAPPY:
        return LIST_V2_SNAPPY
    if lists == "v2":
        return LIST_V2
    if lists == "codecs":
        return LIST_CODECS
    return LISTS if lists else BATCHES if batch else CASES


def dimensions(name):
    if name in INDEXED_COLUMNS and name.startswith("mixed "):
        return 8, ROWS // 8, GROUP // 8, PAGE // 8
    if name in LIST_INDEXED:
        rows = ROWS // LIST_LENGTHS[name.partition(" / ")[0]]
        return 1, rows, rows // 4, rows // 32
    if name in LIST_FALLBACK:
        page = LIST_PAGE_ROWS[name.split()[0]]
        return 1, 32*page, 16*page, page
    if name in FALLBACK:
        return 1, ROWS, FALLBACK_GROUP, PAGE
    if name in LISTS or name in LIST_CODECS or name in LIST_V2_SNAPPY:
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
    if name in LIST_INDEXED:
        return fixture(name.rsplit(" ", 1)[0].replace(" / indexed ", " / V2 "))
    if name in FLAT_V2 or name in INDEXED_COLUMNS:
        optional, enc, _ = (FLAT_V2 if name in FLAT_V2 else INDEXED_COLUMNS)[name]
        rng = random.Random(942)
        values = []
        dense = total = 0
        for i in range(ROWS):
            nullable = (i // (ROWS // 8)) % 2 if optional == -1 else optional
            if rng.randrange(5) == 0 and nullable:
                values.append(None)
                continue
            raw = rng.randrange(-2**63, 2**63)
            if " periodic " in name:
                raw = dense % (64 if enc == "dict" else 256)
            elif " increasing " in name:
                total += 1 + raw % 16
                raw = total
            elif enc == "dict":
                raw = raw % 64 - 32
            values.append(raw)
            dense += 1
        return values
    if name in LIST_FALLBACK:
        return mixed_lists(name)
    if name in FALLBACK:
        optional, _, _ = FALLBACK[name]
        rng = random.Random(845)
        values = []
        for group in range(ROWS // FALLBACK_GROUP):
            base = group * FALLBACK_GROUP
            keys = ([rng.randrange(-2**63, 2**63) for _ in range(11*PAGE)] if "random" in name
                    else list(range(base, base+11*PAGE)))
            if len(set(keys)) != len(keys):
                raise ValueError("fallback keys must be distinct")
            # Four low-cardinality pages, then eight pages covering
            # exactly 65,536 keys. The next page introduces key 65,537.
            values.extend(None if optional and i % 5 == 0 else keys[i % 64] for i in range(4*PAGE))
            values.extend(keys[:8*PAGE])
            values.extend(None if optional and i % 5 == 1 else keys[8*PAGE+i] for i in range(3*PAGE))
            values.extend(keys[i % 64] for i in range(PAGE))
        return values
    if name in LIST_CODECS or name in LIST_V2_SNAPPY:
        # Keep list boundaries and nulls byte-identical across all policies.
        source = fixture(name.partition(" / ")[0])
        if name.endswith(" periodic"):
            period = 64 if LIST_V2_SNAPPY[name][1] == "dict" else 256
            index = 0
            for row in source:
                if row:
                    for i, v in enumerate(row):
                        if v is not None:
                            row[i] = index % period
                            index += 1
            return source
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


def command(profile, op, batch=False, lists=False, name=""):
    if is_v2(lists, name) and op == "write":
        op = "v2-indexed-write" if lists == INDEXED or name in INDEXED_COLUMNS else "v2-nocrc-write"
    if lists:
        return ("list-reuse-" if profile == "reuse" else "list-") + op
    if batch or (name in INDEXED_COLUMNS and name.startswith("mixed ")):
        op = "batch-" + op
    return ("flat-reuse-" if profile == "reuse" else "flat-") + op


def header(batch, lists=False, flat_v2=False):
    if flat_v2 == FLAT_INDEXED:
        return ["compressed_data_pages", "columns", *HEADER]
    if flat_v2 or lists in (V2_SNAPPY, MIXED_LIST, INDEXED):
        return ["compressed_data_pages", *HEADER]
    return ["columns", *HEADER] if batch else HEADER


def measure(cpu, path, batch=False, lists=False, fallback=False, flat_v2=False):
    cases = cases_for(batch, lists, fallback, flat_v2)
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
        writer.writerow(header(batch, lists, flat_v2))
        for name, (optional, enc, codec) in cases.items():
            print(name, file=sys.stderr, flush=True)
            width, rows, group, page = dimensions(name)
            values = fixture(name)
            columns = [values[i:i+rows] for i in range(0, len(values), rows)]
            flags = [False, True]*4 if optional == -1 else [optional] * width
            if lists:
                raw.write_bytes(test_list.transport(values))
            else:
                raw.write_bytes(batch_transport(columns, flags) if batch or width > 1 else transport(values, optional))
            args = (group, page, enc, codec)
            for k in SETTINGS:
                os.environ.pop(k, None)
            bench.ENGINES["rattle"] = (bench.RT, "")
            compressed = {}
            for engine, dst in files.items():
                bench.invoke(engine, command("default", "write", batch, lists, name), raw, dst, 1, *args)
                if lists:
                    compressed[engine] = test_list.layout(
                        dst.read_bytes(), values, *args, v2=is_v2(lists, name),
                        prefix=(12, 65536) if lists == MIXED_LIST else None, indexed=lists == INDEXED)
                    if lists == V2_SNAPPY and name.endswith(" periodic") and compressed[engine] != 4:
                        raise ValueError(f"{engine} left periodic V2 data pages uncompressed")
                else:
                    compressed[engine] = layout(
                        dst.read_bytes(), rows, flags, *args, v2_columns=columns if flat_v2 else None,
                        indexed=flat_v2 == FLAT_INDEXED, full_histograms=engine == "rattle",
                        prefix=(lambda g, i: (12, 65536)) if fallback else None)
                    if flat_v2 and " periodic snappy" in name and compressed[engine] != rows//page:
                        raise ValueError(f"{engine} left periodic flat data pages uncompressed")
                if pq.ParquetFile(dst).read().to_pydict() != {f"c{i}": v for i, v in enumerate(columns)}:
                    raise ValueError("PyArrow mismatch")
                for reader in ENGINES:
                    bench.invoke(reader, command("default", "read", batch, lists, name), dst, result, 1)
                    bench.same(raw, result)
            for profile in PROFILES:
                for k, v in SETTINGS.items():
                    if profile in ("both-tuned", "glibc-only"):
                        os.environ[k] = v
                    else:
                        os.environ.pop(k, None)
                bench.ENGINES["rattle"] = (retained if profile == "both-tuned" else bench.RT, "")
                for op in ("read", "write"):
                    cmd = command(profile, op, batch, lists, name)
                    for run in range(bench.ROUNDS):
                        order = ENGINES if run % 2 == 0 else ENGINES[::-1]
                        for engine in order:
                            producer = "typed" if op == "read" else engine
                            file = files[producer]
                            if op == "read":
                                times = bench.invoke(engine, cmd, file, result, REPS)
                                bench.same(raw, result)
                            else:
                                times = bench.invoke(engine, cmd, raw, result, REPS, *args)
                                bench.same(file, result)
                            prefix = []
                            if flat_v2 or lists in (V2_SNAPPY, MIXED_LIST, INDEXED):
                                prefix.append(compressed[producer])
                            if batch or flat_v2 == FLAT_INDEXED:
                                prefix.append(width)
                            writer.writerow(prefix + [name, int(optional), enc, codec, rows, group, page,
                                             cpu, model, profile, engine, cmd, file.stat().st_size, run, *times])
                f.flush()


def load(path, batch=False, lists=False, fallback=False, flat_v2=False):
    return _load(path, batch, lists, fallback, flat_v2)[:3]


def _load(path, batch, lists, fallback, flat_v2):
    compressed = {}
    cases = cases_for(batch, lists, fallback, flat_v2)
    samples, sizes, cpus = {}, {}, set()
    with path.open() as f:
        records = csv.reader(f)
        if next(records, None) != header(batch, lists, flat_v2):
            raise ValueError("wrong flat sample header")
        for row in records:
            pages = int(row.pop(0)) if flat_v2 or lists in (V2_SNAPPY, MIXED_LIST, INDEXED) else None
            width = int(row.pop(0)) if batch or flat_v2 == FLAT_INDEXED else 1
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
            if pages is not None:
                limit = 0 if codec == "none" else width*int(rows)//int(page)
                require_all = " periodic" in name or not is_v2(lists, name)
                if (not 0 <= pages <= limit or compressed.setdefault(file, pages) != pages
                        or (require_all and pages != limit)):
                    raise ValueError(f"invalid compressed page count {key}")
            samples[key] = timings[bench.WARMUP:]
    expected = {(name, p, e, command(p, op, batch, lists, name), i) for name in cases for p in PROFILES
                for e in ENGINES for op in ("read", "write") for i in range(bench.ROUNDS)}
    if samples.keys() != expected or len(cpus) != 1 or min(cpus)[0] < 0 or not min(cpus)[1]:
        raise ValueError("expected a complete flat matrix on one CPU")
    return samples, sizes, cpus.pop(), compressed


def report(path, revision, batch=False, lists=False, fallback=False, flat_v2=False):
    samples, sizes, (cpu, model), compressed = _load(path, batch, lists, fallback, flat_v2)
    cases = cases_for(batch, lists, fallback, flat_v2)
    title = "Multi-column nullable" if batch else "Compact"
    archive = "nullable.csv" if batch else "flat.csv"
    shape = ("262,144 optional INT64 cells per file, 2,048 rows per group and 512 rows per V1 page"
             if batch else f"One V1 leaf, {ROWS:,} rows, {GROUP:,} rows per group and {PAGE:,} per page")
    representation = ["Both readers use the same arrow-rs file. Values are compact and optional columns",
                      "carry one i16 definition level per row. Both writers omit statistics, indexes and CRCs."]
    if flat_v2 == FLAT_INDEXED:
        title = "Indexed compact V2"
        archive = "flat-indexed-repeat.csv" if path.name == "flat-indexed-repeat.csv" else "flat-indexed.csv"
        shape = "262,144 cells, four row groups and eight V2 pages per column per group"
        representation[1:] = [
            "carry one i16 definition level per row. Mixed files alternate four required columns",
            "with four nullable columns. Single-column inputs have 262,144 rows, mixed inputs 32,768.",
            "The writers emit chunk statistics and both page indexes, without CRCs or inline page statistics.",
            "The wire check compares source values, nulls, bounds, level counts and actual page locations.",
            "Full reads decode all columns without loading the indexes. The readers share the arrow-rs file.",
            "PLAIN and split use the same random values. Dictionary inputs have 64 keys and delta inputs",
            "increase by 1–16. Nullable columns have 20% null probability. The codec pairs share inputs.",
        ]
    elif flat_v2:
        title, archive = "Compact V2", "flat-v2.csv"
        shape = f"One V2 leaf, {ROWS:,} rows, {GROUP:,} rows per group and {PAGE:,} per page"
        representation[1:] = [
            "carry one i16 definition level per row. Both writers omit value statistics, indexes and CRCs.",
            "The wire check verifies page boundaries, optional levels, null counts, encodings and page counts.",
            "Nullable inputs have 20% null probability. PLAIN, split and delta share random signed INT64s.",
            "Dictionary keys use 64 values. Increasing delta uses steps of 1–16. Periodic inputs cycle",
            "through 0–255 (0–63 for dictionary) and advance only on present values.",
            "Both writers compress all periodic Snappy data pages. Other pages may store raw values.",
            "Compressed page counts exclude dictionaries. Definition levels always remain uncompressed.",
        ]
    if fallback:
        title, archive = "Dictionary fallback on flat", "flat-fallback.csv"
        shape = "262,144 rows per file, two row groups and 16 V1 data pages per group"
        representation.extend([
            "Both writers have a 512 KiB dictionary limit. Each group starts with four pages of",
            "64 recurring keys, then eight pages covering 65,536 distinct keys. The next three",
            "pages introduce more keys. The last page repeats the first 64 keys.",
            "Nullable inputs contain nulls in the first four and the three overflow pages.",
            "The wire check requires a 65,536-entry dictionary, 12 RLE_DICTIONARY pages, then",
            "four PLAIN pages. Both readers use the arrow-rs output even after the switch.",
        ])
    if lists:
        title, archive = "Nullable LIST of", "lists.csv"
        shape = "Four row groups per file and one uncompressed PLAIN V1 page per group"
        representation = [
            "Both readers use the same arrow-rs file. Both APIs use compact i64 values",
            "and i16 repetition and definition levels. Writers omit statistics, indexes and CRCs.",
            "Each range describes nonempty lists. The inputs also include null and empty lists",
            "and 20% null probability per element. Row counts are 131,072, 32,768 and 4,096.",
        ]
        if lists == INDEXED:
            title = "Indexed V2 LIST of"
            archive = "list-indexed-repeat.csv" if path.name == "list-indexed-repeat.csv" else "list-indexed.csv"
            shape = "Four row groups of eight V2 data pages per file"
            representation[1:] = [
                "and i16 repetition and definition levels. Both writers emit column and offset indexes,",
                "chunk statistics and level histograms. Neither writes page CRCs or inline page statistics.",
                "Full-column reads decode all values and levels without requesting the page indexes.",
                "The wire check independently verifies bounds, counts, offsets, page sizes and level streams.",
                "Short inputs have 131,072 rows and long inputs have 4,096. Both include null and empty",
                "lists with 20% null probability per element. PLAIN and split share signed random values.",
                "Dictionary uses 64 keys and delta uses steps of 1 to 16. The codec pairs share inputs.",
            ]
        if lists == MIXED_LIST:
            title, archive = "Dictionary fallback on LIST of", "list-fallback.csv"
            shape = "Two groups of 16 data pages with 4,096, 1,024 or 128 lists per page"
            representation[1:] = [
                "and i16 repetition and definition levels. Both omit value statistics, indexes and CRCs.",
                "Both writers report page counts by encoding. The harness checks them against page headers.",
                "Each page contains null and empty lists, 2,048 null elements and 8,192 values.",
                "Both writers use a 512 KiB dictionary limit. Each group starts with four pages of",
                "64 recurring keys, then eight pages covering 65,536 keys. Three pages introduce",
                "new keys. The last page returns to the first 64 keys and remains PLAIN.",
                "The wire check verifies both level streams, a 65,536-key dictionary and exactly",
                "12 RLE_DICTIONARY pages followed by four PLAIN pages. V1 compresses the whole",
                "page body with Snappy. V2 leaves levels uncompressed and can skip value compression.",
            ]
        if lists in V2_MODES:
            title, archive = "V2 LIST of", "list-v2.csv"
            shape = "Four row groups per file and one uncompressed V2 data page per group"
            representation.extend([
                "The wire check requires V2 data pages without CRCs from both writers.",
                "PLAIN, split and random delta use identical signed INT64 values. Increasing delta",
                "uses steps of 1 to 16. Dictionary inputs have 64 keys. All share the same levels.",
            ])
        if lists == V2_SNAPPY:
            title, archive = "Snappy V2 LIST of", "list-v2-snappy.csv"
            shape = "Four row groups per file with the Snappy codec and one V2 data page per group"
            representation.extend([
                "Periodic inputs cycle through 0–255 (0–63 for dictionary) at non-null positions.",
                "Both writers compress every periodic data page. For other inputs a writer can store",
                "the original value bytes if compression would expand them. Levels remain uncompressed.",
                "Page counts below exclude dictionary pages. They come from the V2 compression flag",
                "and independent Snappy decoding of the value bytes before timing.",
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
    subsets = {}
    wins = [0] * len(PROFILES)
    stable = 0
    timings = []
    close = []
    for name in cases:
        for op in ("read", "write"):
            cells = []
            for j, profile in enumerate(PROFILES):
                times = [[samples[name, profile, e, command(profile, op, batch, lists, name), i]
                          for i in range(bench.ROUNDS)] for e in ENGINES]
                rt, rs = [statistics.median(t for run in runs for t in run) for runs in times]
                wins[j] += rs > rt
                rounds = [statistics.median(b) / statistics.median(a) for a, b in zip(*times)]
                stable += min(rounds) > 1
                if compressed:
                    if flat_v2:
                        family = name.split()[0]
                    elif lists == INDEXED:
                        family = cases[name][2]
                    elif lists == MIXED_LIST:
                        family = name.split()[1]
                    else:
                        family = "Periodic" if name.endswith(" periodic") else "Original"
                    key = family, op
                    subsets.setdefault(key, []).append((rs/rt, min(rounds) > 1))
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
    if compressed:
        lines.extend(["", "## Speed by input family", ""])
        if lists == V2_SNAPPY:
            lines.extend(["Periodic inputs require all four data pages compressed by both writers.",
                          "Original inputs repeat the uncompressed V2 fixtures with Snappy enabled."])
        lines.extend(["The median and minimum summarize pooled ratios within each row.", "",
                      "| Inputs | Operation | Pooled wins | Wins in all rounds | Median | Minimum |",
                      "|---|---|---:|---:|---:|---:|"])
        for (label, op), cells in subsets.items():
            ratios, leads = zip(*cells)
            count = len(cells)
            lines.append(f"| {label} | {op} | {sum(x > 1 for x in ratios)}/{count} | "
                         f"{sum(leads)}/{count} | {statistics.median(ratios):.3f}× | {min(ratios):.3f}× |")
        pages = "32" if flat_v2 or lists in (MIXED_LIST, INDEXED) else "four"
        if flat_v2 == FLAT_INDEXED:
            pages = "32 (single) or 256 (mixed)"
        lines.extend(["", f"## Snappy-compressed data pages out of {pages}", "",
                      "| Case | parquet-rt | arrow-rs |", "|---|---:|---:|"])
        for name in cases:
            lines.append(f"| {name} | {compressed[name, 'rattle']} | {compressed[name, 'typed']} |")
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
    modes.add_argument("--flat-indexed", dest="flat_v2", action="store_const", const=FLAT_INDEXED,
                       help="measure indexed V2 required, nullable and mixed eight-column files")
    modes.add_argument("--flat-v2", action="store_true",
                       help="measure required and nullable V2 INT64 encodings without optional CRCs")
    modes.add_argument("--flat-fallback", dest="fallback", action="store_true",
                       help="measure a dictionary-to-PLAIN switch in flat INT64 column chunks")
    modes.add_argument("--lists", action="store_true", help="measure nullable lists of nullable integers")
    modes.add_argument("--list-v2", dest="lists", action="store_const", const="v2",
                       help="measure uncompressed V2 LIST encodings without page CRCs")
    modes.add_argument("--list-v2-snappy", dest="lists", action="store_const", const=V2_SNAPPY,
                       help="measure Snappy V2 LIST encodings and track compressed data pages")
    modes.add_argument("--list-indexed", dest="lists", action="store_const", const=INDEXED,
                       help="measure indexed LIST V2 writes and full reads on matched page boundaries")
    modes.add_argument("--list-fallback", dest="lists", action="store_const", const=MIXED_LIST,
                       help="measure LIST dictionary fallback on matched V1 and V2 page boundaries")
    modes.add_argument("--list-codecs", dest="lists", action="store_const", const="codecs",
                       help="measure PLAIN and dictionary lists with and without Snappy")
    modes.add_argument("--batch", action="store_true", help="measure 2 to 128 optional columns")
    args = parser.parse_args()
    if args.measure:
        measure(args.cpu, args.path, args.batch, args.lists, args.fallback, args.flat_v2)
    text, losses = report(args.path, args.revision, args.batch, args.lists, args.fallback, args.flat_v2)
    print(text, end="")
    sys.exit(int(args.strict and losses > 0))
