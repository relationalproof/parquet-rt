//! Independent reference implementation and benchmark driver.
mod flat;
mod list;
mod physical;
mod scan;
use std::{env, fs, hint::black_box, sync::Arc, time::Instant};

use arrow_array::{Array, Int64Array, RecordBatch};
use arrow_schema::{DataType, Field, Schema};
use bytes::Bytes;
use parquet::{
    arrow::{
        ArrowWriter, arrow_reader::ParquetRecordBatchReaderBuilder,
        arrow_writer::ArrowWriterOptions,
    },
    basic::{Compression, Encoding},
    column::{page::Page, reader::get_typed_column_reader},
    data_type::Int64Type,
    file::{
        properties::{EnabledStatistics, WriterProperties, WriterVersion},
        reader::{FileReader, SerializedFileReader},
        writer::SerializedFileWriter,
    },
    schema::{parser::parse_message_type, types::Type},
};

fn props(group: usize, page: usize) -> WriterProperties {
    WriterProperties::builder()
        .set_writer_version(WriterVersion::PARQUET_1_0)
        .set_compression(Compression::UNCOMPRESSED)
        .set_dictionary_enabled(false)
        .set_encoding(Encoding::PLAIN)
        .set_statistics_enabled(EnabledStatistics::None)
        .set_offset_index_disabled(true)
        .set_data_page_size_limit(page * 8)
        .set_data_page_row_count_limit(page)
        .set_write_batch_size(page)
        .set_max_row_group_row_count(Some(group))
        .build()
}

fn encode(
    cols: &[Vec<i64>],
    schema: Arc<Type>,
    config: Arc<WriterProperties>,
    group: usize,
    out: &mut Vec<u8>,
) {
    let rows = cols[0].len();
    let bytes = rows * cols.len() * 8;
    out.clear();
    out.reserve(bytes + bytes / 128 + 4096);
    let mut file = SerializedFileWriter::new(out, schema, config).unwrap();
    for start in (0..rows).step_by(group) {
        let mut rg = file.next_row_group().unwrap();
        for values in cols {
            let mut col = rg.next_column().unwrap().unwrap();
            let chunk = &values[start..rows.min(start + group)];
            let n = col
                .typed::<Int64Type>()
                .write_batch(chunk, None, None)
                .unwrap();
            assert_eq!(n, chunk.len());
            col.close().unwrap();
        }
        rg.close().unwrap();
    }
    file.into_inner().unwrap();
}

fn decode(data: Bytes, cols: &mut Vec<Vec<i64>>) {
    let file = SerializedFileReader::new(data).unwrap();
    let meta = file.metadata().file_metadata();
    cols.resize_with(meta.schema_descr().num_columns(), Vec::new);
    for col in cols.iter_mut() {
        col.clear();
        col.reserve(meta.num_rows() as usize);
    }
    for g in 0..file.num_row_groups() {
        let rg = file.get_row_group(g).unwrap();
        let rows = rg.metadata().num_rows() as usize;
        for (i, values) in cols.iter_mut().enumerate() {
            let mut reader = get_typed_column_reader::<Int64Type>(rg.get_column_reader(i).unwrap());
            let counts = reader.read_records(rows, None, None, values).unwrap();
            assert_eq!(counts, (rows, rows, rows));
        }
    }
}

// Retain one reader per row group so whole columns can be appended in order.
fn decode_matrix(data: Bytes, values: &mut Vec<i64>) {
    let file = SerializedFileReader::new(data).unwrap();
    let meta = file.metadata().file_metadata();
    let columns = meta.schema_descr().num_columns();
    let rows = meta.num_rows() as usize;
    let groups: Vec<_> = (0..file.num_row_groups())
        .map(|g| file.get_row_group(g).unwrap())
        .collect();
    values.clear();
    values.reserve(rows * columns);
    for i in 0..columns {
        for rg in &groups {
            let count = rg.metadata().num_rows() as usize;
            let mut reader = get_typed_column_reader::<Int64Type>(rg.get_column_reader(i).unwrap());
            let counts = reader.read_records(count, None, None, values).unwrap();
            assert_eq!(counts, (count, count, count));
        }
    }
    assert_eq!(values.len(), rows * columns);
}

// Match Rattle's owned segments, with identical payload thresholds and
// row-group boundaries. Joining the final result is only for validation.
fn encode_segments(
    cols: &[Vec<i64>],
    schema: Arc<Type>,
    config: Arc<WriterProperties>,
    group: usize,
) -> Vec<Vec<u8>> {
    let rows = cols[0].len();
    let bytes = rows * cols.len() * 8;
    let buffer = |n: usize| {
        let n = n.min(4194304);
        Vec::with_capacity(n + n / 128 + 4096)
    };
    let mut parts = Vec::new();
    let mut payload = 0;
    let mut file = SerializedFileWriter::new(buffer(bytes), schema, config).unwrap();
    for start in (0..rows).step_by(group) {
        let mut rg = file.next_row_group().unwrap();
        for values in cols {
            let mut col = rg.next_column().unwrap().unwrap();
            let chunk = &values[start..rows.min(start + group)];
            let n = col
                .typed::<Int64Type>()
                .write_batch(chunk, None, None)
                .unwrap();
            assert_eq!(n, chunk.len());
            col.close().unwrap();
        }
        rg.close().unwrap();
        let end = rows.min(start + group);
        payload += (end - start) * cols.len() * 8;
        if end != rows && payload >= 4194304 {
            file.flush().unwrap();
            let next = buffer((rows - end) * cols.len() * 8);
            parts.push(std::mem::replace(file.inner_mut(), next));
            payload = 0;
        }
    }
    parts.push(file.into_inner().unwrap());
    parts
}

fn decode_batches(data: Bytes) -> Vec<Vec<Vec<i64>>> {
    let file = SerializedFileReader::new(data).unwrap();
    let meta = file.metadata().file_metadata();
    let batch = |n: usize| {
        (0..meta.schema_descr().num_columns())
            .map(|_| Vec::with_capacity(n.min(524288)))
            .collect::<Vec<_>>()
    };
    let mut left = meta.num_rows() as usize;
    let mut batches = Vec::new();
    let mut cols = batch(left);
    for g in 0..file.num_row_groups() {
        let rg = file.get_row_group(g).unwrap();
        let rows = rg.metadata().num_rows() as usize;
        for (i, values) in cols.iter_mut().enumerate() {
            let mut reader = get_typed_column_reader::<Int64Type>(rg.get_column_reader(i).unwrap());
            let counts = reader.read_records(rows, None, None, values).unwrap();
            assert_eq!(counts, (rows, rows, rows));
        }
        left -= rows;
        if left != 0 && cols[0].len() >= 524288 {
            batches.push(cols);
            cols = batch(left);
        }
    }
    batches.push(cols);
    batches
}

fn arrow_encode(batch: &RecordBatch, config: WriterProperties) -> Vec<u8> {
    let bytes = batch.num_rows() * batch.num_columns() * 8;
    let out = Vec::with_capacity(bytes + bytes / 128 + 4096);
    let options = ArrowWriterOptions::new()
        .with_properties(config)
        .with_skip_arrow_metadata(true);
    let mut writer = ArrowWriter::try_new_with_options(out, batch.schema(), options).unwrap();
    writer.write(batch).unwrap();
    writer.into_inner().unwrap()
}

fn arrow_decode(data: Bytes) -> Vec<RecordBatch> {
    let builder = ParquetRecordBatchReaderBuilder::try_new(data).unwrap();
    let rows = builder.metadata().file_metadata().num_rows() as usize;
    builder
        .with_batch_size(rows.max(1))
        .build()
        .unwrap()
        .map(Result::unwrap)
        .collect()
}

fn timed<T>(n: usize, mut f: impl FnMut() -> T) -> T {
    // Drop each result before starting the next iteration.
    for i in 0..n {
        let start = Instant::now();
        let v = black_box(f());
        let ns = start.elapsed().as_nanos();
        println!("{ns}");
        if i + 1 == n {
            return v;
        }
    }
    panic!("expected at least one repetition")
}

fn timed_output<T: Default>(n: usize, reuse: bool, mut f: impl FnMut(&mut T)) -> T {
    if reuse {
        let mut out = T::default();
        timed(n, || {
            f(&mut out);
            black_box(&out);
        });
        out
    } else {
        timed(n, || {
            let mut out = T::default();
            f(&mut out);
            out
        })
    }
}

fn raw(cols: &[Vec<i64>]) -> Vec<u8> {
    cols.iter()
        .flatten()
        .flat_map(|v| v.to_le_bytes())
        .collect()
}

// Verify the *actual* layout independently before comparing timings.
fn check_layout(data: Bytes, rows: usize, cols: usize, group: usize, page: usize) {
    let file = SerializedFileReader::new(data).unwrap();
    let meta = file.metadata().file_metadata();
    assert_eq!(meta.num_rows(), rows as i64);
    assert_eq!(meta.schema_descr().num_columns(), cols);
    assert_eq!(file.num_row_groups(), rows.div_ceil(group));
    for i in 0..cols {
        let desc = meta.schema_descr().column(i);
        assert_eq!(desc.name(), format!("c{i}"));
        assert_eq!(desc.max_def_level(), 0);
        assert_eq!(desc.max_rep_level(), 0);
        assert_eq!(desc.physical_type(), parquet::basic::Type::INT64);
    }
    for g in 0..file.num_row_groups() {
        let rg = file.get_row_group(g).unwrap();
        let count = group.min(rows - g * group);
        assert_eq!(rg.metadata().num_rows(), count as i64);
        for i in 0..cols {
            let col = rg.metadata().column(i);
            assert_eq!(col.compression(), Compression::UNCOMPRESSED);
            assert!(col.statistics().is_none());
            let mut pages = rg.get_column_page_reader(i).unwrap();
            for start in (0..count).step_by(page) {
                let p = pages.next().unwrap().unwrap();
                assert!(matches!(p, Page::DataPage { .. }));
                assert_eq!(p.num_values() as usize, page.min(count - start));
                assert_eq!(p.encoding(), Encoding::PLAIN);
            }
            assert!(pages.next().is_none());
        }
    }
}

fn print_indexes(data: Bytes) {
    use parquet::file::{
        page_index::column_index::ColumnIndexMetaData as Index,
        serialized_reader::ReadOptionsBuilder,
    };
    let options = ReadOptionsBuilder::new().with_page_index().build();
    let file = SerializedFileReader::new_with_options(data, options).unwrap();
    let meta = file.metadata();
    let indexes = meta.page_index().unwrap();
    for g in 0..meta.num_row_groups() {
        for c in 0..meta.row_group(g).num_columns() {
            let col = indexes.column_index(g, c).unwrap();
            let pages = indexes.offset_index(g, c).unwrap().page_locations();
            assert_eq!(pages.len(), col.num_pages() as usize);
            let chunk = meta.row_group(g).column(c);
            let mut pos = chunk.data_page_offset();
            for (i, p) in pages.iter().enumerate() {
                assert_eq!(pos, p.offset);
                pos += i64::from(p.compressed_page_size);
                let (min, max) = match col {
                    Index::INT32(v) => (
                        v.min_value(i).copied().map(i64::from),
                        v.max_value(i).copied().map(i64::from),
                    ),
                    Index::INT64(v) => (v.min_value(i).copied(), v.max_value(i).copied()),
                    _ => panic!("expected integer page"),
                };
                let value = |v: Option<i64>| v.map_or_else(|| "null".to_owned(), |x| x.to_string());
                println!(
                    "{g} {c} {} {} {} {}",
                    p.first_row_index,
                    col.null_count(i).unwrap(),
                    value(min),
                    value(max)
                );
            }
            assert_eq!(pos, chunk.data_page_offset() + chunk.compressed_size());
        }
    }
}

fn check_bloom(data: Bytes) {
    use parquet::file::{properties::ReaderProperties, serialized_reader::ReadOptionsBuilder};
    let props = ReaderProperties::builder()
        .set_read_bloom_filter(true)
        .build();
    let options = ReadOptionsBuilder::new()
        .with_reader_properties(props)
        .build();
    let file = SerializedFileReader::new_with_options(data, options).unwrap();
    let mut first = 0i64;
    for g in 0..file.num_row_groups() {
        let group = file.get_row_group(g).unwrap();
        let end = first + group.metadata().num_rows();
        let filter = group.get_column_bloom_filter(0).unwrap();
        for v in first..end {
            assert!(filter.check(&v));
        }
        assert!((-100..0i64).any(|v| !filter.check(&v)));
        first = end;
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let input = Bytes::from(fs::read(&args[2]).unwrap());
    if args[1] == "bloom" {
        return check_bloom(input);
    }
    if args[1] == "indexes" {
        return print_indexes(input);
    }
    if args[1] == "check" {
        let param = |i: usize| args[i].parse::<usize>().unwrap();
        return check_layout(input, param(3), param(4), param(5), param(6));
    }
    let n = args[4].parse().unwrap();
    let out = match args[1].as_str() {
        "uint-scan" | "uint-reuse-scan" => scan::run(&args, input, n),
        "fp-read"
        | "fp-reuse-read"
        | "fp-write"
        | "fp-reuse-write"
        | "fp-nullable-read"
        | "fp-nullable-reuse-read"
        | "fp-nullable-write"
        | "fp-nullable-reuse-write"
        | "binary-read"
        | "binary-write"
        | "binary-reuse-read"
        | "binary-reuse-write" => physical::run(&args, input, n),
        "list-read"
        | "list-write"
        | "list-reuse-read"
        | "list-reuse-write"
        | "list-v2-indexed-write"
        | "list-reuse-v2-indexed-write"
        | "list-v2-nocrc-write"
        | "list-reuse-v2-nocrc-write" => list::run(&args, input, n),
        "flat-read"
        | "flat-write"
        | "flat-reuse-read"
        | "flat-reuse-write"
        | "flat-batch-read"
        | "flat-batch-write"
        | "flat-reuse-batch-read"
        | "flat-reuse-batch-write"
        | "flat-v2-indexed-write"
        | "flat-reuse-v2-indexed-write"
        | "flat-batch-v2-indexed-write"
        | "flat-reuse-batch-v2-indexed-write"
        | "flat-v2-nocrc-write"
        | "flat-reuse-v2-nocrc-write"
        | "flat-batch-v2-nocrc-write"
        | "flat-reuse-batch-v2-nocrc-write" => flat::run(&args, input, n),
        op @ ("read" | "reuse-read") => {
            let cols = timed_output(n, op == "reuse-read", |out| decode(input.clone(), out));
            raw(&cols)
        }
        op @ ("matrix-read" | "reuse-matrix-read") => {
            let values = timed_output(n, op == "reuse-matrix-read", |out| {
                decode_matrix(input.clone(), out)
            });
            raw(std::slice::from_ref(&values))
        }
        "seg-read" => {
            let batches = timed(n, || decode_batches(input.clone()));
            let mut data = Vec::new();
            for i in 0..batches[0].len() {
                for batch in &batches {
                    for v in &batch[i] {
                        data.extend_from_slice(&v.to_le_bytes());
                    }
                }
            }
            data
        }
        "arrow-read" => {
            let batches = timed(n, || arrow_decode(input.clone()));
            let mut cols = Vec::<Vec<i64>>::new();
            for batch in batches {
                cols.resize_with(batch.num_columns(), Vec::new);
                for (col, array) in cols.iter_mut().zip(batch.columns()) {
                    let a = array.as_any().downcast_ref::<Int64Array>().unwrap();
                    assert_eq!(a.null_count(), 0);
                    col.extend_from_slice(a.values());
                }
            }
            raw(&cols)
        }
        op @ ("write" | "reuse-write" | "arrow-write" | "seg-write") => {
            let count: usize = args[5].parse().unwrap();
            let group = args[6].parse().unwrap();
            let page = args[7].parse().unwrap();
            assert_eq!(input.len() % (8 * count), 0);
            let size = input.len() / count;
            let cols: Vec<Vec<i64>> = (0..count)
                .map(|i| {
                    input[i * size..(i + 1) * size]
                        .chunks_exact(8)
                        .map(|b| i64::from_le_bytes(b.try_into().unwrap()))
                        .collect()
                })
                .collect();
            let config = props(group, page);
            if op != "arrow-write" {
                let fields: String = (0..count)
                    .map(|i| format!("required int64 c{i}; "))
                    .collect();
                let schema = Arc::new(
                    parse_message_type(&format!("message schema {{ {fields} }}")).unwrap(),
                );
                let config = Arc::new(config);
                if op == "seg-write" {
                    timed(n, || {
                        encode_segments(&cols, schema.clone(), config.clone(), group)
                    })
                    .concat()
                } else {
                    timed_output(n, op == "reuse-write", |out| {
                        encode(&cols, schema.clone(), config.clone(), group, out)
                    })
                }
            } else {
                let schema = Arc::new(Schema::new(
                    (0..count)
                        .map(|i| Field::new(format!("c{i}"), DataType::Int64, false))
                        .collect::<Vec<_>>(),
                ));
                let batch = RecordBatch::try_new(
                    schema,
                    cols.into_iter()
                        .map(|v| Arc::new(Int64Array::from(v)) as _)
                        .collect(),
                )
                .unwrap();
                timed(n, || arrow_encode(&batch, config.clone()))
            }
        }
        _ => panic!("unknown operation"),
    };
    fs::write(&args[3], out).unwrap();
}
