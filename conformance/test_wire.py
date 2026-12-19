"""Independent fixed layout and deterministic stress cases for the writer."""
import random
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

import pyarrow.parquet as pq

from conformance.test_pages import PQR, decode

# One required c0=1. Page at 4, footer at 29, group at 57, chunk at 59.
ONE = bytes.fromhex("""
50 41 52 31 15 00 15 10 15 10 2c 15 02 15 00 15 06 15 06 00
00 01 00 00 00 00 00 00 00 15 02 19 2c 48 06 73 63 68 65 6d
61 15 02 00 15 04 25 00 18 02 63 30 00 16 02 19 1c 19 1c 26
00 1c 15 04 19 25 00 06 19 18 02 63 30 15 00 16 02 16 32 16
32 26 08 00 00 16 32 16 02 00 00 3e 00 00 00 50 41 52 31
""")


def number(n):
    b = bytearray()
    n *= 2
    while n >= 128:
        b.append(128 | (n & 127))
        n >>= 7
    return b + bytes([n])


def single_page(data, packed, codec):
    """Adjust counts and sizes in the independent Compact Protocol V1 fixture."""
    rows = number(len(data) // 8)
    header = (ONE[4:7] + number(len(data)) + ONE[8:9] + number(len(packed))
              + ONE[10:12] + rows + ONE[13:21])
    size = number(len(header) + len(data))
    footer = (ONE[29:54] + rows + ONE[55:74] + number(codec) + ONE[75:76] + rows
              + ONE[77:78] + size + ONE[79:80] + number(len(header) + len(packed))
              + ONE[81:86] + size + ONE[87:88] + rows + ONE[89:-8])
    return b"PAR1" + header + packed + footer + struct.pack("<I", len(footer)) + b"PAR1"


class Wire(unittest.TestCase):
    def test_file_version(self):
        with tempfile.TemporaryDirectory() as d:
            raw, pq_file = Path(d) / "one.raw", Path(d) / "one.parquet"
            raw.write_bytes(struct.pack("<q", 1))
            subprocess.run([PQR, "write", raw, pq_file, "1", "1", "1", "1"],
                           check=True, stdout=subprocess.DEVNULL)
            self.assertEqual(pq_file.read_bytes(), ONE)
            for v in (1, 2):
                data = bytearray(ONE)
                data[30] = 2 * v
                pq_file.write_bytes(data)
                self.assertEqual(decode(pq_file), raw.read_bytes())

    def test_corrupt_metadata(self):
        changes = [
            (10, 0x1c, "wrong page header"), (32, 0x1c, "empty schema"),
            (58, 0x0c, "wrong column count"), (59, 0x18, "external or invalid"),
            (63, 2, "column type"), (71, 88, "wrong column path"),
            (76, 4, "bad chunk length"), (80, 2, "bad chunk length"),
            (82, 0, "overlapping"), (88, 4, "too many rows"),
            (88, 0, "column length mismatch"), (54, 4, "incomplete file"),
        ]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "one.parquet"
            path.write_bytes(ONE)
            self.assertEqual(decode(path), struct.pack("<q", 1))
            for index, value, error in changes:
                with self.subTest(offset=index):
                    data = bytearray(ONE)
                    data[index] = value
                    path.write_bytes(data)
                    with self.assertRaisesRegex(ValueError, error):
                        decode(path)

    def test_generated_tables(self):
        rng = random.Random(47)
        with tempfile.TemporaryDirectory() as d:
            src, path, dst = (Path(d) / name for name in ("in", "pq", "out"))
            for i in range(40):
                rows = rng.choice([0, 1, 2, 15, 16, 127, 128, 129, 511])
                count = rng.choice([1, 2, 3, 14, 15, 16])
                group, page = rng.randint(1, 130), rng.randint(1, 31)
                with self.subTest(i=i, shape=(rows, count, group, page)):
                    data = rng.randbytes(rows * count * 8)
                    src.write_bytes(data)
                    subprocess.run([PQR, "reuse-write", src, path, "2", str(count), str(group),
                                    str(page)], check=True, timeout=5, stdout=subprocess.DEVNULL)
                    subprocess.run([PQR, "reuse-read", path, dst, "2"], check=True, timeout=5,
                                   stdout=subprocess.DEVNULL)
                    self.assertEqual(dst.read_bytes(), data)
                    table = pq.read_table(path)
                    self.assertEqual(table.column_names, [f"c{j}" for j in range(count)])
                    self.assertEqual(table.shape, (rows, count))
                    self.assertEqual(b"".join(struct.pack(f"<{rows}q", *c.to_pylist())
                                              for c in table.columns), data)

    def test_packed_levels(self):
        from conformance.test_pages import inspect
        from conformance.test_physical import rewrite
        # Change ONE to an optional column with five rows, three PLAIN
        # values and an MSB-first BIT_PACKED definition byte.
        data = bytearray(ONE)
        for offset in (7, 9):
            data[offset] = 2 * 25
        for offset in (12, 54, 76, 88):
            data[offset] = 2 * 5
        data[16] = data[67] = 2 * 4
        data[47] = 2
        for offset in (78, 80, 86):
            data[offset] = 2 * 42
        data[21:29] = bytes([0b10110000]) + struct.pack("<3q", 1, -8, 15)
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "old.parquet"
            src.write_bytes(data)
            expected = [1, None, -8, 15, None]
            self.assertEqual(inspect(src), [("c0", 8, True, expected)])
            self.assertEqual(rewrite(src, Path(d) / "modern")[0].to_pylist(), expected)

    def test_skip_index_page(self):
        from conformance.test_physical import rewrite
        import zlib
        body = b"index"
        crc = zlib.crc32(body)
        # Compact protocol CRC field is a signed i32 encoded with zigzag.
        check = bytearray()
        x = ((crc << 1) ^ -(crc >> 31)) & 0xffffffff
        while x >= 128:
            check.append(128 | (x & 127))
            x >>= 7
        check.append(x)
        page = b"\x15\x02\x15\x0a\x15\x0a\x15" + check + b"\x2c\0\0" + body
        data = bytearray(ONE)
        for offset in (78, 80, 86):
            data[offset] += len(page) * 2
        data[29:29] = page
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "in", Path(d) / "out"
            src.write_bytes(data)
            self.assertEqual(decode(src), struct.pack("<q", 1))
            self.assertEqual(rewrite(src, dst).to_pydict(), {"c0": [1]})
            self.assertEqual(dst.read_bytes(), ONE)
            data[28 + len(page)] ^= 1
            src.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "page checksum mismatch"):
                decode(src)

    def test_write_index_page(self):
        import zlib
        from conformance.test_matrix import java, run
        with tempfile.TemporaryDirectory() as d:
            raw, dst, page, plain = (Path(d) / name for name in ("raw", "out", "payload", "plain"))
            raw.write_bytes(struct.pack("<q", 1))
            plain.write_bytes(ONE)
            body = b"index"
            page.write_bytes(body)
            run(PQR, "index-page", raw, dst, page, "1")
            crc = zlib.crc32(body)
            zigzag = ((crc << 1) ^ -(crc >> 31)) & 0xffffffff
            check = bytearray()
            while zigzag >= 128:
                check.append((zigzag & 127) | 128)
                zigzag >>= 7
            check.append(zigzag)
            envelope = b"\x15\x02\x15\x0a\x15\x0a\x15" + check + b"\x2c\0\0" + body
            expected = bytearray(ONE)
            for offset in (78, 80, 86):
                expected[offset] += len(envelope) * 2
            expected[-8] += 2
            expected[83:83] = b"\x16" + number(29)  # ColumnMetaData.index_page_offset
            expected[29:29] = envelope
            self.assertEqual(dst.read_bytes(), expected)
            self.assertEqual(decode(dst), raw.read_bytes())
            self.assertEqual(pq.read_table(dst).to_pydict(), {"c0": [1]})
            from conformance.idl import footer
            from conformance.test_details import details
            run(PQR, "details", dst, page)
            self.assertEqual(page.read_bytes(), details(footer(dst.read_bytes())))
            java("compare", dst, plain)

    def test_binary_extension(self):
        from conformance.idl import footer
        from conformance.test_matrix import run
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "extended", Path(d) / "out"

            def append(field):
                # Preserve the final STOP and update the little-endian footer length.
                length = int.from_bytes(ONE[-8:-4], "little")
                return ONE[:-9] + field + b"\x00" + struct.pack("<I", length + len(field)) + b"PAR1"

            # Compact Protocol field IDs in long form are zigzag-encoded i16s.
            prefix = b"\x08" + number(32767)
            payload = bytes(range(256))
            data = append(prefix + b"\x80\x02" + payload)
            self.assertEqual(footer(data), footer(ONE))
            src.write_bytes(data)
            self.assertEqual(decode(src), struct.pack("<q", 1))
            self.assertEqual(pq.read_table(src).to_pydict(), {"c0": [1]})
            run(PQR, "physical-properties", src, dst)
            self.assertNotIn(payload, dst.read_bytes())
            self.assertEqual(decode(dst), struct.pack("<q", 1))
            for bad in (prefix + b"\x80\x02" + payload[:12], b"\x08" + number(32768) + b"\x00"):
                src.write_bytes(append(bad))
                with self.assertRaises(ValueError):
                    decode(src)
