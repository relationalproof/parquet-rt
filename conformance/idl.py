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
