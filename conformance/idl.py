"""Independent Compact Protocol reader/writer generated from the pinned Apache IDL."""
import thriftpy2
from thriftpy2.protocol import TCompactProtocol
from thriftpy2.transport import TMemoryBuffer

from conformance.test_pages import ROOT

spec = thriftpy2.load(str(ROOT / ".cache/parquet-format/src/main/thrift/parquet.thrift"),
                      module_name="apache_parquet_thrift")


def parse(cls, data):
    stream = TMemoryBuffer(data)
    obj = cls()
    obj.read(TCompactProtocol(stream))
    return obj, len(data) - len(stream.getvalue())


def exact(cls, data):
    obj, size = parse(cls, data)
    if size != len(data):
        raise ValueError("trailing Thrift data")
    return obj


def pack(obj):
    stream = TMemoryBuffer()
    obj.write(TCompactProtocol(stream))
    return stream.getvalue()


def footer(data):
    size = int.from_bytes(data[-8:-4], "little")
    return exact(spec.FileMetaData, data[-8-size:-8])


def replace_footer(data, meta):
    size = int.from_bytes(data[-8:-4], "little")
    payload = pack(meta)
    return data[:-8-size] + payload + len(payload).to_bytes(4, "little") + b"PAR1"


def check_page_encodings(column, pages):
    """Compare writer-provided counts with independently parsed page headers."""
    from collections import Counter

    actual = sorted((e.page_type, e.encoding, e.count) for e in column.encoding_stats or [])
    expected = sorted((kind, enc, count) for (kind, enc), count in Counter(pages).items())
    if actual != expected:
        raise ValueError("page encoding counts differ from headers")


def level_stream(data, bits, count):
    """Inspect one hybrid level stream without using either benchmark reader."""
    out = bytearray()
    pos = 0
    mask = (1 << bits)-1
    while len(out) < count:
        header = 0
        for shift in range(0, 35, 7):
            if pos >= len(data):
                raise ValueError("truncated level header")
            byte = data[pos]
            pos += 1
            header |= (byte & 127) << shift
            if byte < 128:
                break
        else:
            raise ValueError("oversized level header")
        run = header >> 1
        left = count - len(out)
        if not run or pos >= len(data):
            raise ValueError("empty or truncated level run")
        if header & 1:
            end = pos + run*bits
            if run > (left+7)//8 or end > len(data):
                raise ValueError("invalid packed levels")
            for at in range(pos, end, bits):
                word = int.from_bytes(data[at:at+bits], "little")
                for shift in range(0, 8*bits, bits):
                    out.append((word >> shift) & mask)
            pos = end
        else:
            if run > left or data[pos] > mask:
                raise ValueError("invalid repeated level")
            out.extend(data[pos:pos+1]*run)
            pos += 1
    if pos != len(data):
        raise ValueError("trailing levels")
    return out[:count]
