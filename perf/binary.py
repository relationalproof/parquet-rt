"""Nullable binary seeds and independent checks for the physical I/O matrix."""
import random

import pyarrow as pa
import pyarrow.parquet as pq

ROWS = 65536
TYPES = {"BYTE_ARRAY": (pa.binary(), None, 6), "FIXED_LEN_BYTE_ARRAY": (pa.binary(16), "16s", 7)}


def cases(shapes):
    return tuple((kind, shape, enc, codec) for kind in TYPES for shape in shapes
                 for enc in ("plain", "length" if kind == "BYTE_ARRAY" else "split")
                 for codec in ("none", "snappy"))


CASES = cases(("random", "periodic"))
MIXED = cases(("skewed", "prefix"))


def dense(items, variable):
    return b"".join((len(v).to_bytes(4, "little") if variable else b"") + v for v in items if v is not None)


def seed(path, kind, shape, rows):
    typ, _, tag = TYPES[kind]
    rng = random.Random(958)
    levels = bytes(rng.randrange(5) != 0 for _ in range(rows))
    rng = random.Random(381)
    count = sum(levels)
    if shape == "prefix":
        values = (b"acct-id/" + rng.randbytes(rng.randrange(32) if tag == 6 else 8) for _ in range(count))
    elif shape == "skewed" and tag == 6:
        values = (rng.randbytes(rng.randrange(512, 4097) if rng.randrange(128) == 0 else rng.randrange(24))
                  for _ in range(count))
    elif shape == "skewed":
        pool = [rng.randbytes(16) for _ in range(32)]
        values = (rng.choice(pool) if rng.randrange(10) else rng.randbytes(16) for _ in range(count))
    elif shape in ("random", "periodic"):
        period = 256 if shape == "periodic" else count
        pattern = [rng.randbytes(i % 32 if tag == 6 else 16) for i in range(period)]
        values = (pattern[i % period] for i in range(count))
    else:
        raise ValueError("unknown binary distribution")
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
    return cursor-start, b"".join(items), list(map(len, items))


def check_lengths(stream, expected):
    """Decode the DELTA_BINARY_PACKED length prefix independently of the three readers."""
    cursor = 0

    def take(size):
        nonlocal cursor
        if cursor + size > len(stream):
            raise ValueError("short delta length stream")
        cursor += size
        return stream[cursor-size:cursor]

    def varint(signed=False):
        value = 0
        for shift in range(0, 35, 7):
            byte = take(1)[0]
            value |= (byte & 127) << shift
            if byte < 128:
                return (value >> 1) ^ -(value & 1) if signed else value
        raise ValueError("invalid length varint")

    block, minis, count = varint(), varint(), varint()
    if (count != len(expected) or not block or block % 128 or not minis or block % minis
            or (block // minis) % 32):
        raise ValueError("invalid delta length header")
    first = varint(True)
    actual = [first] if count else []
    per = block // minis
    while len(actual) < count:
        base = varint(True)
        for width in take(minis):
            if len(actual) == count:
                break
            if width > 32:
                raise ValueError("invalid delta length width")
            bits = int.from_bytes(take(per*width//8), "little")
            for _ in range(min(per, count-len(actual))):
                actual.append(actual[-1] + base + (bits & ((1 << width)-1)))
                bits >>= width
    if actual != expected or cursor != len(stream):
        raise ValueError("wrong delta lengths or trailing bytes")
