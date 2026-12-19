"""Identical indexed UINT64 range queries through both low-level readers."""
import argparse
import csv
from functools import lru_cache
from hashlib import sha256
import itertools
import os
from pathlib import Path
from statistics import median
import struct
import tempfile

import pyarrow as pa
import pyarrow.parquet as pq

import bench
from conformance.idl import exact, footer, parse, spec
from perf.compare import PROFILES
from perf.floats import ENGINES, REPS, configure

ROWS, GROUP, PAGE = 262144, 65536, 4096
MID = 1 << 63
RANGES = {"absent": (MID + ROWS, MID + ROWS + 1),
          "narrow": (MID - 2048, MID + 2047),
          "half": (MID - ROWS//2, MID + ROWS//2 - 1)}
FILES = tuple(itertools.product(("sorted", "permuted"), ("plain", "delta"), ("none", "snappy")))
CASES = [(*file, query) for file in FILES for query in RANGES]
HEADER = ["input", "encoding", "codec", "query", "rows", "group_rows", "page_rows", "low", "high",
          "decoded", "skipped", "hits", "file_bytes", "sha256", "cpu", "processor", "profile", "engine",
          "command", "round", *(f"warmup_{i}_ns" for i in range(bench.WARMUP)),
          *(f"sample_{i}_ns" for i in range(bench.SAMPLES))]


def command(profile):
    return "uint-reuse-scan" if profile == "reuse" else "uint-scan"


@lru_cache(maxsize=2)
def values(shape):
    # An odd multiplier permutes all positions modulo the power-of-two row count.
    step = {"sorted": 1, "permuted": 104729}[shape]
    return [MID - ROWS + 2*((i*step) % ROWS) for i in range(ROWS)]


@lru_cache(maxsize=6)
def expected(shape, query):
    low, high = RANGES[query]
    source = values(shape)
    rows = bytearray()
    decoded = 0
    for start in range(0, ROWS, PAGE):
        page = source[start:start+PAGE]
        decoded += int(low <= max(page) and high >= min(page))
        for i, v in enumerate(page, start):
            if low <= v <= high:
                rows.extend(struct.pack("<QQ", i, v))
    skipped = ROWS//PAGE - decoded
    return (decoded, skipped, len(rows)//16), struct.pack("<QQQ", 0, decoded, skipped) + rows


def fixture(path, case):
    shape, enc, codec = case
    schema = pa.schema([pa.field("x", pa.uint64(), nullable=False)])
    table = pa.Table.from_arrays([pa.array(values(shape), pa.uint64())], schema=schema)
    pq.write_table(table, path, use_dictionary=False, row_group_size=GROUP, write_batch_size=PAGE,
                   max_rows_per_page=PAGE, write_page_index=True, data_page_version="2.0",
                   store_schema=False, compression=codec,
                   column_encoding="PLAIN" if enc == "plain" else "DELTA_BINARY_PACKED")
    data = path.read_bytes()
    meta = footer(data)
    if (not pq.read_table(path).equals(table) or len(meta.row_groups) != ROWS//GROUP
            or not meta.column_orders or meta.column_orders[0].TYPE_ORDER is None):
        raise ValueError("wrong scan input")
    for g, group in enumerate(meta.row_groups):
        col, = group.columns
        def index(kind, name):
            start = getattr(col, name + "_offset")
            return exact(kind, data[start:start+getattr(col, name + "_length")])
        bounds = index(spec.ColumnIndex, "column_index")
        pages = index(spec.OffsetIndex, "offset_index").page_locations
        if (group.num_rows != GROUP or len(pages) != GROUP//PAGE or
                col.meta_data.codec != int(codec == "snappy") or col.meta_data.dictionary_page_offset is not None):
            raise ValueError("wrong scan chunk")
        for i, p in enumerate(pages):
            start = g*GROUP + i*PAGE
            page = values(shape)[start:start+PAGE]
            header, n = parse(spec.PageHeader, data[p.offset:p.offset+p.compressed_page_size])
            v2 = header.data_page_header_v2
            if (p.first_row_index != i*PAGE or header.crc is not None or header.type != 3
                    or n + header.compressed_page_size != p.compressed_page_size
                    or v2.num_rows != PAGE or v2.num_nulls or v2.encoding != (0 if enc == "plain" else 5)
                    or bounds.min_values[i] != struct.pack("<Q", min(page))
                    or bounds.max_values[i] != struct.pack("<Q", max(page))):
                raise ValueError("wrong scan page")
    return len(data), sha256(data).hexdigest()
