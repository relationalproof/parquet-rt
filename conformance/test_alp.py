"""Independent ALP reconstruction for single-page required float columns."""
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.test_pages import PQR
from conformance.test_physical import rewrite


def reference(page, fmt, count):
    # Check our V1 value encoding field and isolate the payload.
    header, marker, data = page.partition(bytes([0x15, 20, 0x15, 6, 0x15, 6, 0, 0]))
    if not marker or not header.startswith(bytes([0x15, 0])):
        raise ValueError("expected V1 ALP page")
    return decode_vectors(data, fmt, count)


def decode_vectors(data, fmt, count):
    mode, encoding, log, n = struct.unpack_from("<BBBI", data)
    if (mode, encoding, n) != (0, 0, count) or not 3 <= log <= 15:
        raise ValueError("invalid ALP header")
    width = struct.calcsize(fmt)
    size = 1 << log
    vectors = (count + size - 1) // size
    pos = 7 + 4 * vectors
    out = bytearray()

    def rounded(x):
        return struct.unpack(fmt, struct.pack(fmt, x))[0]

    for v in range(vectors):
        if pos != 7 + struct.unpack_from("<I", data, 7 + 4 * v)[0]:
            raise ValueError("bad ALP offset")
        e, f, exceptions = struct.unpack_from("<BBH", data, pos)
        base = int.from_bytes(data[pos+4:pos+4+width], "little", signed=True)
        bits = data[pos+4+width]
        pos += 5 + width
        length = min(size, n - v * size)
        nbytes = (bits * length + 7) // 8
        packed = int.from_bytes(data[pos:pos+nbytes], "little")
        pos += nbytes
        start = len(out)
        for i in range(length):
            val = base + ((packed >> (i * bits)) & ((1 << bits) - 1))
            decoded = rounded(rounded(val) * rounded(10 ** f)) * rounded(10 ** -e)
            out.extend(struct.pack(fmt, decoded))
        indices = struct.unpack_from(f"<{exceptions}H", data, pos)
        pos += 2 * exceptions
        for i in indices:
            p = start + i * width
            out[p:p+width] = data[pos:pos+width]
            pos += width
    if pos != len(data):
        raise ValueError("trailing ALP data")
    return out


class Alp(unittest.TestCase):
    def test_write_alp(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst, plain = (Path(d) / name for name in ("in", "out", "plain"))
            for fmt, typ in [("<f", pa.float32()), ("<d", pa.float64())]:
                values = [i / 4 for i in range(-600, 600)] + [-0.0, float("nan"), float("inf")]
                table = pa.Table.from_arrays([pa.array(values, typ)],
                                             schema=pa.schema([pa.field("x", typ, nullable=False)]))
                pq.write_table(table, src, use_dictionary=False)
                subprocess.run([PQR, "physical-alp", src, dst], check=True, timeout=10)
                raw = dst.read_bytes()
                page = raw[4:len(raw) - 8 - int.from_bytes(raw[-8:-4], "little")]
                expected = table.column(0).chunk(0).buffers()[1].to_pybytes()
                self.assertEqual(reference(page, fmt, len(values)), expected)
                result = rewrite(dst, plain)
                self.assertEqual(result.column(0).chunk(0).buffers()[1].to_pybytes(), expected)
