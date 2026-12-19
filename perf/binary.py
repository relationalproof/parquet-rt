"""Nullable binary seeds and independent checks for the physical I/O matrix."""
import random

import pyarrow as pa
import pyarrow.parquet as pq

ROWS = 65536
TYPES = {"BYTE_ARRAY": (pa.binary(), None, 6), "FIXED_LEN_BYTE_ARRAY": (pa.binary(16), "16s", 7)}
CASES = tuple((kind, shape, enc, codec) for kind in TYPES for shape in ("random", "periodic")
              for enc in ("plain", "length" if kind == "BYTE_ARRAY" else "split")
              for codec in ("none", "snappy"))


def dense(items, variable):
    return b"".join((len(v).to_bytes(4, "little") if variable else b"") + v for v in items if v is not None)


def seed(path, kind, shape, rows):
    typ, _, tag = TYPES[kind]
    rng = random.Random(958)
    levels = bytes(rng.randrange(5) != 0 for _ in range(rows))
    rng = random.Random(381)
    count = sum(levels) if shape == "random" else 256
    pattern = [rng.randbytes(i % 32 if tag == 6 else 16) for i in range(count)]
    values = iter(pattern * ((rows+count-1)//count)) if count else iter(())
    items = [next(values) if flag else None for flag in levels]
    array = pa.array(items, type=typ)
    pq.write_table(pa.table({"x": array}), path, use_dictionary=False, compression="none", write_statistics=False)
    return levels + dense(items, tag == 6)


def variable_page(data, cursor, count):
    start = cursor
    items = []
    for _ in range(count):
        size = int.from_bytes(data[cursor:cursor+4], "little")
        cursor += 4
        if cursor + size > len(data):
            raise ValueError("invalid expected BYTE_ARRAY length")
        items.append(data[cursor:cursor+size])
        cursor += size
    return cursor-start, b"".join(items)
