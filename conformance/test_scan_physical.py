"""Range scans of flat physical leaves with independent value oracles."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import footer, replace_footer, spec
from conformance.test_matrix import run
from conformance.test_page_index import modify
from conformance.test_pages import CORPUS, PQR


def integer(v, padding=0):
    bits = (~v if v < 0 else v).bit_length()
    return v.to_bytes((bits + 8)//8 + padding, "big", signed=True)


class PhysicalScan(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src, self.dst, self.out = (Path(tmp.name)/name for name in ("input", "rewritten", "hits"))

    def binary(self, path, low, high, column=0):
        a, b = path.parent/"lo", path.parent/"hi"
        a.write_bytes(low)
        b.write_bytes(high)
        self.out.unlink(missing_ok=True)
        process = subprocess.run([PQR, "scan-binary", path, self.out, str(column), a, b],
                                 capture_output=True, timeout=10)
        if process.returncode == 1 and not self.out.exists():
            raise ValueError(process.stderr.decode().strip())
        process.check_returncode()
        data = self.out.read_bytes()
        groups, decoded, skipped = struct.unpack_from("<3Q", data)
        self.assertEqual(groups, 0)
        pos, hits = 24, []
        while pos < len(data):
            row, n = struct.unpack_from("<2Q", data, pos)
            pos += 16
            hits.append((row, data[pos:pos+n]))
            pos += n
        self.assertEqual(pos, len(data))
        return decoded, skipped, hits

    def test_binary_scan(self):
        values = [None]*3 + [b"", b"\0", b"ab", b"bc", None, b"cd", b"\x80", b"\xff", b"\xff\0"]
        fixed = [v.ljust(4, b"\0") if v is not None else None for v in values]
        table = pa.table({"raw": values*2, "fixed": pa.array(fixed*2, pa.binary(4))})
        for version, indexed, dictionary in (("1.0", True, True), ("2.0", True, False),
                                              ("1.0", False, False), ("2.0", False, True)):
            pq.write_table(table, self.src, row_group_size=12, max_rows_per_page=3, write_batch_size=3,
                           data_page_version=version, use_dictionary=dictionary, write_page_index=indexed,
                           write_page_checksum=True, compression="snappy")
            reference = pq.read_table(self.src, page_checksum_verification=True)
            for col in (0, 1):
                for lo, hi in ((b"", b""), (b"b", b"cz"), (b"\x80", b"\xff\xff")):
                    with self.subTest(col=col, version=version, indexed=indexed, low=lo):
                        decoded, skipped, hits = self.binary(self.src, lo, hi, col)
                        self.assertEqual(hits, [(i, v) for i, v in enumerate(reference[col].to_pylist())
                                                if v is not None and lo <= v <= hi])
                        self.assertEqual(decoded+skipped, 8)
                        self.assertEqual(skipped > 0, indexed)

    def test_apache_binary_decimal_scan(self):
        for name in ("fixed_length_decimal", "fixed_length_decimal_legacy", "byte_array_decimal"):
            self.src.write_bytes((CORPUS / "data" / (name+".parquet")).read_bytes())
            col = pq.read_table(self.src)[0]
            expected = [(i, int(v.scaleb(col.type.scale))) for i, v in enumerate(col.to_pylist())
                        if 2 < v <= 6]
            hits = self.binary(self.src, integer(2*10**col.type.scale + 1), integer(6*10**col.type.scale))[2]
            self.assertEqual([(i, int.from_bytes(v, "big", signed=True)) for i, v in hits], expected)

    def test_variable_decimal_scan(self):
        limit = 10**76 - 1
        raw = [-limit, -256, -129, None, None, None, -1, -1, 0, 127, 128, limit]
        values = [None if v is None else integer(v, i%3) for i, v in enumerate(raw)]
        pq.write_table(pa.table({"d": values}), self.src, store_schema=False, write_statistics=False)
        data = self.src.read_bytes()
        meta = footer(data)
        field = meta.schema[1]
        field.precision, field.scale = 76, 4
        field.logicalType = spec.LogicalType(DECIMAL=spec.DecimalType(scale=4, precision=76))
        self.src.write_bytes(replace_footer(data, meta))
        for enc in ("plain", "dict", "length", "delta"):
            run(PQR, "physical-indexed", self.src, self.dst, enc, "snappy", "3")
            for lo, hi, count in ((-1, -1, 1), (-limit, -129, 1), (-129, 127, 3), (1, 99, 0), (128, limit, 1)):
                with self.subTest(enc=enc, lo=lo, hi=hi):
                    self.assertEqual(self.binary(self.dst, integer(lo, 3), integer(hi)),
                                     (count, 4-count, [(i, values[i]) for i, v in enumerate(raw)
                                                       if v is not None and lo <= v <= hi]))
            indexed = self.dst.read_bytes()
            no_order = footer(indexed)
            no_order.column_orders = None
            self.dst.write_bytes(replace_footer(indexed, no_order))
            self.assertEqual(self.binary(self.dst, integer(128), integer(limit))[:2], (4, 0))
        with self.assertRaisesRegex(ValueError, "empty decimal"):
            self.binary(self.src, b"", b"\0")
        with self.assertRaisesRegex(ValueError, "reversed range"):
            self.binary(self.src, b"\0", b"\xff")
        self.dst.write_bytes(modify(indexed, "column_index", lambda x: x.min_values.__setitem__(0, b"")))
        with self.assertRaisesRegex(ValueError, "invalid decimal page"):
            self.binary(self.dst, b"\0", b"\1")

    def test_fixed_decimal_scan(self):
        values = [-128, -2, None, 0, 5, 128, 10**29, 10**30-1]
        table = pa.table({"d": pa.array(values, pa.decimal128(30, 0))})
        pq.write_table(table, self.src, write_statistics=False)
        for enc in ("plain", "dict", "delta", "split"):
            run(PQR, "physical-indexed", self.src, self.dst, enc, "snappy", "2")
            width = footer(self.dst.read_bytes()).schema[1].type_length
            self.assertEqual(self.binary(self.dst, integer(0), integer(5)),
                             (2, 2, [(3, bytes(width)), (4, (5).to_bytes(width, "big"))]))
        pq.write_table(pa.table({"integer": [1], "list": [[b"a"]]}), self.src)
        with self.assertRaisesRegex(ValueError, "unsupported binary"):
            self.binary(self.src, b"", b"z")
        with self.assertRaisesRegex(ValueError, "expected flat"):
            self.binary(self.src, b"", b"z", 1)
