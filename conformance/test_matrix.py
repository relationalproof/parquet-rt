"""Five independent Parquet implementations, one shared, dense signed-i64 case."""
import os
import random
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from conformance.test_pages import ROOT, PQR, decode, inspect

RS = ROOT / "arrow/target/release/arrow-baseline"
ENGINES = ("rattle", "arrow-rs", "duckdb", "pyarrow", "java")


def run(*args):
    subprocess.run(args, check=True, timeout=30, stdout=subprocess.DEVNULL)


def java(*args):
    cp = os.pathsep.join(str(ROOT / ".cache" / part) for part in ("classes", "java/*"))
    run("java", "-cp", cp, "Interop", *args)


class Matrix(unittest.TestCase):
    def test_five_engines(self):
        rng = random.Random(17)
        cols = [[-(2**63), 2**63 - 1, 0, -1, 1] +
                [rng.randrange(-2**63, 2**63) for _ in range(252)] for _ in range(2)]
        raw = b"".join(struct.pack("<257q", *c) for c in cols)
        names = ["c0", "c1"]
        schema = pa.schema([pa.field(n, pa.int64(), nullable=False) for n in names])
        table = pa.Table.from_arrays([pa.array(c) for c in cols], schema=schema)
        with tempfile.TemporaryDirectory() as d, duckdb.connect() as db:
            folder = Path(d)
            src = folder / "input.raw"
            src.write_bytes(raw)
            run(PQR, "write", src, folder / "rattle.parquet", "1", "2", "100", "19")
            run(RS, "arrow-write", src, folder / "arrow-rs.parquet", "1", "2", "100", "19")
            pq.write_table(table, folder / "pyarrow.parquet", compression=None,
                           use_dictionary=False, write_page_checksum=True)
            db.execute("CREATE TABLE numbers (c0 BIGINT, c1 BIGINT)")
            db.executemany("INSERT INTO numbers VALUES (?,?)", list(zip(*cols)))
            db.execute("COPY numbers TO ? (FORMAT PARQUET, COMPRESSION UNCOMPRESSED, "
                       "DICTIONARY_SIZE_LIMIT 0, PARQUET_VERSION V1)", [str(folder / "duckdb.parquet")])
            java("write", d)
            java("read", d, *ENGINES)
            for writer in ENGINES:
                path = folder / f"{writer}.parquet"
                with self.subTest(writer=writer, reader="pyarrow"):
                    meta = pq.ParquetFile(path)
                    if writer == "duckdb":
                        self.assertEqual(meta.schema.column(0).converted_type, "INT_64")
                    if writer == "rattle":
                        run(RS, "check", path, "257", "2", "100", "19")
                    t = pq.read_table(path, page_checksum_verification=True)
                    self.assertEqual(t.column_names, names)
                    self.assertEqual(t.schema.types, [pa.int64()] * 2)
                    self.assertEqual(t.to_pydict(), dict(zip(names, cols)))
                with self.subTest(writer=writer, reader="rattle"):
                    self.assertEqual(decode(path), raw)
                    self.assertEqual(inspect(path),
                        [(n, 8, writer == "duckdb", c) for n, c in zip(names, cols)])
                with self.subTest(writer=writer, reader="arrow-rs"):
                    out = folder / f"{writer}.raw"
                    run(RS, "arrow-read", path, out, "1")
                    self.assertEqual(out.read_bytes(), raw)
                with self.subTest(writer=writer, reader="duckdb"):
                    rows = db.execute("SELECT c0, c1 FROM read_parquet(?)", [str(path)])
                    self.assertEqual(rows.fetchall(), list(zip(*cols)))
