//! Typed Parquet FLOAT/DOUBLE I/O. Decode the writer's seed outside the timer.
use super::*;
use parquet::data_type::{DataType as Physical, DoubleType, FloatType};

fn read<T: Physical>(data: Bytes, out: &mut Vec<T::T>) {
    let file = SerializedFileReader::new(data).unwrap();
    let meta = file.metadata().file_metadata();
    let rows = meta.num_rows() as usize;
    assert_eq!(meta.schema_descr().num_columns(), 1);
    assert_eq!(meta.schema_descr().column(0).max_def_level(), 0);
    out.clear();
    out.reserve(rows);
    for g in 0..file.num_row_groups() {
        let group = file.get_row_group(g).unwrap();
        let n = group.metadata().num_rows() as usize;
        let mut col = get_typed_column_reader::<T>(group.get_column_reader(0).unwrap());
        assert_eq!(col.read_records(n, None, None, out).unwrap(), (n, n, n));
    }
    assert_eq!(out.len(), rows);
}

fn run_typed<T: Physical>(
    args: &[String],
    input: Bytes,
    n: usize,
    bytes: impl Fn(&T::T, &mut Vec<u8>),
) -> Vec<u8> {
    let reuse = args[1].starts_with("fp-reuse-");
    if args[1].ends_with("-read") {
        let values = timed_output(n, reuse, |v| read::<T>(input.clone(), v));
        let mut result = Vec::with_capacity(std::mem::size_of_val(values.as_slice()));
        for v in &values {
            bytes(v, &mut result);
        }
        return result;
    }
    let mut values = Vec::new();
    read::<T>(input, &mut values);
    let rows = values.len();
    let size = std::mem::size_of_val(values.as_slice());
    let schema = Arc::new(
        parse_message_type(&format!("message schema {{ REQUIRED {} x; }}", args[5])).unwrap(),
    );
    let props = Arc::new(
        WriterProperties::builder()
            .set_writer_version(WriterVersion::PARQUET_2_0)
            .set_encoding(match args[6].as_str() {
                "plain" => Encoding::PLAIN,
                "split" => Encoding::BYTE_STREAM_SPLIT,
                _ => panic!("invalid encoding"),
            })
            .set_compression(match args[7].as_str() {
                "none" => Compression::UNCOMPRESSED,
                "snappy" => Compression::SNAPPY,
                _ => panic!("invalid codec"),
            })
            .set_dictionary_enabled(false)
            .set_statistics_enabled(EnabledStatistics::None)
            .set_offset_index_disabled(true)
            .set_data_page_size_limit(usize::MAX)
            .set_data_page_row_count_limit(rows)
            .set_write_batch_size(rows)
            .set_max_row_group_row_count(Some(rows))
            .build(),
    );
    timed_output(n, reuse, |out: &mut Vec<u8>| {
        out.clear();
        out.reserve(size + size / 128 + 4096);
        let mut file = SerializedFileWriter::new(out, schema.clone(), props.clone()).unwrap();
        let mut group = file.next_row_group().unwrap();
        let mut column = group.next_column().unwrap().unwrap();
        let written = column
            .typed::<T>()
            .write_batch(&values, None, None)
            .unwrap();
        assert_eq!(written, rows);
        column.close().unwrap();
        group.close().unwrap();
        file.into_inner().unwrap();
    })
}

pub fn run(args: &[String], input: Bytes, n: usize) -> Vec<u8> {
    match args[5].as_str() {
        "FLOAT" => run_typed::<FloatType>(args, input, n, |v, out| {
            out.extend_from_slice(&v.to_le_bytes())
        }),
        "DOUBLE" => run_typed::<DoubleType>(args, input, n, |v, out| {
            out.extend_from_slice(&v.to_le_bytes())
        }),
        _ => panic!("expected FLOAT or DOUBLE"),
    }
}
