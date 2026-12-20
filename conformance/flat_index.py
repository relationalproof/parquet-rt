"""Validate compact flat INT64 statistics and indexes using the original rows."""
import struct

from conformance.idl import exact, spec
from conformance.test_page_index import region


def summary(rows, optional):
    dense = [x for x in rows if x is not None]
    nulls = len(rows) - len(dense)
    bins = [nulls, len(dense)] if optional else [len(dense)]
    return nulls, bins, (min(dense), max(dense)) if dense else None


def histogram(actual, expected, required=False):
    # Some writers omit the only bin for a level whose maximum is zero.
    if (required or actual is not None) and actual != expected:
        raise ValueError("wrong flat level histogram")


def check(data, chunk, rows, optional, page, locations, *, full_histograms=False):
    meta = chunk.meta_data
    idx = exact(spec.ColumnIndex, region(data, chunk, "column_index"))
    offsets = exact(spec.OffsetIndex, region(data, chunk, "offset_index"))
    if [(p.offset, p.compressed_page_size, p.first_row_index) for p in offsets.page_locations] != locations:
        raise ValueError("wrong flat page locations")
    count, bins, bounds = summary(rows, optional)
    stats, size = meta.statistics, meta.size_statistics
    expected = tuple(struct.pack("<q", x) for x in bounds) if bounds else (None, None)
    if (stats.null_count != count or (stats.min_value, stats.max_value) != expected
            or (bounds and (not stats.is_min_value_exact or not stats.is_max_value_exact))):
        raise ValueError("wrong flat chunk statistics")
    histogram(size and size.repetition_level_histogram, [len(rows)], full_histograms)
    histogram(size and size.definition_level_histogram, bins, optional or full_histograms)
    repetitions, definitions, nulls, minimum, maximum, pairs = [], [], [], [], [], []
    for start in range(0, len(rows), page):
        values = rows[start:start+page]
        count, bins, bounds = summary(values, optional)
        repetitions.append(len(values))
        definitions.extend(bins)
        nulls.append(count)
        minimum.append(struct.pack("<q", bounds[0]) if bounds else b"")
        maximum.append(struct.pack("<q", bounds[1]) if bounds else b"")
        if bounds:
            pairs.append(bounds)
    histogram(idx.repetition_level_histograms, repetitions, full_histograms)
    histogram(idx.definition_level_histograms, definitions, optional or full_histograms)
    if (idx.null_counts != nulls or idx.null_pages != [not x for x in minimum]
            or idx.min_values != minimum or idx.max_values != maximum):
        raise ValueError("wrong flat page bounds or null counts")
    if idx.boundary_order not in (0, 1, 2):
        raise ValueError("unknown flat boundary order")
    for a, b in zip(pairs, pairs[1:]):
        if ((idx.boundary_order == 1 and (a[0] > b[0] or a[1] > b[1]))
                or (idx.boundary_order == 2 and (a[0] < b[0] or a[1] < b[1]))):
            raise ValueError("wrong flat boundary order")
