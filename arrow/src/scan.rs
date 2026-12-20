//! Low-level scan baseline for the required and LIST UINT64 fixtures in perf.scan.
use bytes::Bytes;
use parquet::{
    column::reader::get_typed_column_reader,
    data_type::Int64Type,
    file::{
        page_index::column_index::ColumnIndexMetaData,
        reader::{FileReader, SerializedFileReader},
        serialized_reader::ReadOptionsBuilder,
    },
};

#[derive(Default)]
struct Hits {
    rows: Vec<usize>,
    values: Vec<u64>,
    decoded: usize,
    skipped: usize,
}

fn scan(data: Bytes, low: u64, high: u64, out: &mut Hits) {
    out.rows.clear();
    out.values.clear();
    out.decoded = 0;
    out.skipped = 0;
    let options = ReadOptionsBuilder::new().with_page_index().build();
    let file = SerializedFileReader::new_with_options(data, options).unwrap();
    let meta = file.metadata();
    let indexes = meta.page_index().unwrap();
    let mut base = 0;
    let mut values = Vec::new();
    let mut defs = Vec::new();
    let mut reps = Vec::new();
    let desc = meta.file_metadata().schema_descr().column(0);
    let repeated = desc.max_rep_level() != 0;
    for g in 0..meta.num_row_groups() {
        let rows = meta.row_group(g).num_rows() as usize;
        let ColumnIndexMetaData::INT64(bounds) = indexes.column_index(g, 0).unwrap() else {
            panic!("expected INT64")
        };
        let pages = indexes.offset_index(g, 0).unwrap().page_locations();
        let mut reader = None;
        let mut cursor = 0;
        for (i, page) in pages.iter().enumerate() {
            let min = *bounds.min_value(i).unwrap() as u64;
            let max = *bounds.max_value(i).unwrap() as u64;
            if low > max || high < min {
                out.skipped += 1;
                continue;
            }
            // Open only on a hit and skip consecutive excluded pages together.
            let col = reader.get_or_insert_with(|| {
                let rg = file.get_row_group(g).unwrap();
                get_typed_column_reader::<Int64Type>(rg.get_column_reader(0).unwrap())
            });
            let first = page.first_row_index as usize;
            let end = pages
                .get(i + 1)
                .map_or(rows, |p| p.first_row_index as usize);
            if first > cursor {
                assert_eq!(col.skip_records(first - cursor).unwrap(), first - cursor);
            }
            values.clear();
            let n = end - first;
            out.decoded += 1;
            if repeated {
                defs.clear();
                reps.clear();
                let (records, dense, levels) = col
                    .read_records(n, Some(&mut defs), Some(&mut reps), &mut values)
                    .unwrap();
                assert_eq!((records, dense, levels), (n, values.len(), reps.len()));
                assert_eq!(defs.len(), levels);
                let mut next = base + first;
                let mut input = values.iter();
                let present = desc.max_def_level();
                for (&d, &r) in defs.iter().zip(&reps) {
                    next += usize::from(r == 0);
                    if d == present {
                        let v = *input.next().unwrap() as u64;
                        if low <= v && v <= high {
                            out.rows.push(next - 1);
                            out.values.push(v);
                        }
                    }
                }
                assert_eq!(next, base + end);
                assert!(input.next().is_none());
            } else {
                let counts = col.read_records(n, None, None, &mut values).unwrap();
                assert_eq!(counts, (n, n, n));
                for (j, &v) in values.iter().enumerate() {
                    let v = v as u64;
                    if low <= v && v <= high {
                        out.rows.push(base + first + j);
                        out.values.push(v);
                    }
                }
            }
            cursor = end;
        }
        base += rows;
    }
}

pub fn run(args: &[String], input: Bytes, n: usize) -> Vec<u8> {
    let low = args[5].parse().unwrap();
    let high = args[6].parse().unwrap();
    let hits = super::timed_output(n, args[1] == "uint-reuse-scan", |out| {
        scan(input.clone(), low, high, out)
    });
    let mut bytes = Vec::new();
    for count in [0, hits.decoded, hits.skipped] {
        bytes.extend_from_slice(&(count as u64).to_le_bytes());
    }
    for (row, value) in hits.rows.into_iter().zip(hits.values) {
        bytes.extend_from_slice(&(row as u64).to_le_bytes());
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    bytes
}
