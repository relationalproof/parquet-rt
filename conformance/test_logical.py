"""Independent logical labels over otherwise ordinary physical inputs."""
from pathlib import Path
import subprocess
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from conformance.idl import footer, replace_footer, spec
from conformance.test_pages import PQR


class LogicalValues(unittest.TestCase):
    def check(self, typ, values, logical, converted=None, error=None, precision=None):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "input", Path(d) / "rewritten"
            pq.write_table(pa.table({"v": pa.array(values, typ)}), src, store_schema=False,
                           row_group_size=3, use_dictionary=True, compression="snappy")
            data = src.read_bytes()
            meta = footer(data)
            field = meta.schema[1]
            field.logicalType, field.converted_type = logical, converted
            if precision is not None:
                field.scale, field.precision = 0, precision
            src.write_bytes(replace_footer(data, meta))
            for cmd in ("validate-values", "physical", "physical-indexed"):
                out.unlink(missing_ok=True)
                args = [] if cmd == "validate-values" else [out]
                proc = subprocess.run([PQR, cmd, src, *args], capture_output=True, timeout=10)
                self.assertEqual(proc.returncode, int(bool(error)), (logical, cmd, proc.stderr))
                if error:
                    self.assertIn(error.encode(), proc.stderr)
                    self.assertFalse(out.exists())
                elif args:
                    self.assertEqual(footer(out.read_bytes()).schema, meta.schema)

    def test_integer_values(self):
        for bits in (8, 16):
            for signed in (True, False):
                label = spec.LogicalType(INTEGER=spec.IntType(bitWidth=bits, isSigned=signed))
                converted = (15 if signed else 11) + int(bits == 16)
                bound = 1 << (bits - signed)
                lo = -bound if signed else 0
                for tag in (label, None):
                    self.check(pa.int32(), [None, lo, bound-1, 0], tag, converted)
                    for v in (lo-1, bound):
                        self.check(pa.int32(), [lo, None, lo, v], tag, converted, "outside annotated width")
        for bits, typ in ((32, pa.int32()), (64, pa.int64())):
            label = spec.LogicalType(INTEGER=spec.IntType(bitWidth=bits, isSigned=False))
            self.check(typ, [-1, -(1 << (bits-1))], label)

    def test_time_values(self):
        for unit, arm, typ, limit in [
            ("MILLIS", spec.MilliSeconds(), pa.int32(), 86400000),
            ("MICROS", spec.MicroSeconds(), pa.int64(), 86400000000),
            ("NANOS", spec.NanoSeconds(), pa.int64(), 86400000000000),
        ]:
            time = spec.TimeType(isAdjustedToUTC=False, unit=spec.TimeUnit(**{unit: arm}))
            label = spec.LogicalType(TIME=time)
            self.check(typ, [0, limit-1, None], label)
            for v in (-1, limit):
                self.check(typ, [v], label, error="time outside day")

    def test_decimal_values(self):
        for typ, digits, width in [(pa.int32(), 9, 0), (pa.int64(), 18, 0),
                                   (pa.binary(16), 38, 16), (pa.binary(), 76, 33)]:
            def value(n):
                return n.to_bytes(width, "big", signed=True) if width else n
            label = spec.LogicalType(DECIMAL=spec.DecimalType(scale=0, precision=digits))
            for tag in (label, None):
                self.check(typ, [value(n) for n in (0, 10**digits-1, 1-10**digits, -1)],
                           tag, 5, precision=digits)
                for sign in (-1, 1):
                    self.check(typ, [value(sign * 10**digits)], tag, 5, "exceeds precision", digits)
        self.check(pa.binary(), [b""], None, 5, "empty binary decimal", 5)

    def test_text_and_null_values(self):
        self.check(pa.binary(), ["你好".encode(), b"", None], spec.LogicalType(STRING=spec.StringType()))
        for tag in (0, 4, 19):
            self.check(pa.binary(), [b"\xff"], None, tag, "invalid text UTF-8")
        label = spec.LogicalType(UNKNOWN=spec.NullType())
        self.check(pa.int32(), [None, None], label)
        self.check(pa.int32(), [None, 0], label, error="non-null UNKNOWN")

    def test_json_documents(self):
        label = spec.LogicalType(JSON=spec.JsonType())
        self.check(pa.binary(), [b' \t{"x" : [-0.9E+10, null, true, false, {}, []], "y": 2e-4}\r\n',
                                 br'"\"\\\/\b\f\n\r\t\uD840\uDC00"', '"文"'.encode(), b'42',
                                 b'['*128 + b'0' + b']'*128], label)
        for data in [b'', b'01', b'+2', b'-', b'3.', b'2e-', b'NaN', b'null true', b'[0,]',
                     b'{"x":1,}', b'{1:0}', b'{"x" 0}', b'"\n"', b'"abc', br'"\x20"',
                     br'"\u000g"', br'"\u0"', b'['*129 + b'0' + b']'*129]:
            self.check(pa.binary(), [data], None, 19, "invalid JSON document")

    def test_large_decimal_limit(self):
        self.check(pa.binary(), [b"\x01"], None, 5, precision=5000)
        self.check(pa.binary(), [bytes(2000)], None, 5, "decimal validation precision limit", 5000)
