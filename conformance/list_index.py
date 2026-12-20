"""Independent LIST<INT64> index checks against source rows and parsed page boundaries."""
import struct

from conformance.idl import exact, spec
from conformance.test_page_index import region


def summary(rows):
    bins = [0]*4
    low, high = 2**63, -2**63-1
    for row in rows:
        if not row:
            bins[int(row is not None)] += 1
        else:
            for value in row:
                if value is None:
                    bins[2] += 1
                else:
                    bins[3] += 1
                    low = min(low, value)
                    high = max(high, value)
    return bins, [len(rows), sum(bins)-len(rows)], (low, high) if bins[3] else None


def check(data, chunk, rows, page_rows, locations):
    meta = chunk.meta_data
    offsets = exact(spec.OffsetIndex, region(data, chunk, "offset_index"))
    index = exact(spec.ColumnIndex, region(data, chunk, "column_index"))
    if [(x.offset, x.compressed_page_size, x.first_row_index)
            for x in offsets.page_locations] != locations:
        raise ValueError("wrong LIST page locations")
    defs, reps, bounds = summary(rows)
    stats = meta.statistics
    size = meta.size_statistics
    extrema = (None, None) if bounds is None else tuple(struct.pack("<q", v) for v in bounds)
    if (size is None or stats is None or stats.null_count != sum(defs[:3])
            or (stats.min_value, stats.max_value) != extrema
            or size.definition_level_histogram != defs or size.repetition_level_histogram != reps):
        raise ValueError("wrong LIST chunk statistics")
    nulls, minimum, maximum, definitions, repetitions, order = [], [], [], [], [], []
    for start in range(0, len(rows), page_rows):
        d, r, bounds = summary(rows[start:start+page_rows])
        nulls.append(sum(d[:3]))
        definitions.extend(d)
        repetitions.extend(r)
        if bounds:
            order.append(bounds)
        minimum.append(struct.pack("<q", bounds[0]) if bounds else b"")
        maximum.append(struct.pack("<q", bounds[1]) if bounds else b"")
    if (index.null_pages != [not v for v in minimum] or index.null_counts != nulls
            or index.min_values != minimum or index.max_values != maximum
            or index.definition_level_histograms != definitions or index.repetition_level_histograms != repetitions):
        raise ValueError("wrong LIST column index")
    if index.boundary_order not in (0, 1, 2):
        raise ValueError("unknown LIST boundary order")
    for x, y in zip(order, order[1:]):
        if ((index.boundary_order == 1 and (x[0] > y[0] or x[1] > y[1]))
                or (index.boundary_order == 2 and (x[0] < y[0] or x[1] < y[1]))):
            raise ValueError("wrong LIST boundary order")
