//! Typed Parquet floating-point and binary I/O. Decode the writer's seed outside the timer.
use super::*;
use parquet::data_type::{
    ByteArrayType, DataType as Physical, DoubleType, FixedLenByteArrayType, FloatType,
};

fn read<T: Physical>(data: Bytes, optional: bool, result: &mut (Vec<T::T>, Vec<i16>)) {
    let (out, levels) = result;
    let file = SerializedFileReader::new(data).unwrap();
    let meta = file.metadata().file_metadata();
    let rows = meta.num_rows() as usize;
    assert_eq!(meta.schema_descr().num_columns(), 1);
    assert_eq!(
        meta.schema_descr().column(0).max_def_level(),
        i16::from(optional)
    );
    assert_eq!(meta.schema_descr().column(0).max_rep_level(), 0);
    levels.clear();
    if optional {
        levels.reserve(rows);
    }
    out.clear();
    out.reserve(rows);
    for g in 0..file.num_row_groups() {
        let group = file.get_row_group(g).unwrap();
        let n = group.metadata().num_rows() as usize;
        let mut col = get_typed_column_reader::<T>(group.get_column_reader(0).unwrap());
        let (records, _, positions) = col
            .read_records(n, optional.then_some(&mut *levels), None, out)
            .unwrap();
        assert_eq!((records, positions), (n, n));
    }
    assert_eq!(if optional { levels.len() } else { out.len() }, rows);
}

fn run_typed<T: Physical>(
    args: &[String],
    input: Bytes,
    n: usize,
    plain_size: impl Fn(&[T::T]) -> usize,
    bytes: impl Fn(&T::T, &mut Vec<u8>),
) -> Vec<u8> {
    let reuse = args[1].contains("-reuse-");
    let optional = args[1].starts_with("fp-nullable-") || args[1].starts_with("binary-");
    if args[1].ends_with("-read") {
        let (values, levels) = timed_output(n, reuse, |v| read::<T>(input.clone(), optional, v));
        let mut result = Vec::with_capacity(plain_size(&values));
        result.extend(levels.into_iter().map(|d| d as u8));
        for v in &values {
            bytes(v, &mut result);
        }
        return result;
    }
    let mut column = Default::default();
    read::<T>(input, optional, &mut column);
    let (values, levels) = column;
    let rows = if optional { levels.len() } else { values.len() };
    let page = if optional {
        args[8].parse().unwrap()
    } else {
        rows
    };
    let repetition = if optional { "OPTIONAL" } else { "REQUIRED" };
    let size = plain_size(&values);
    let physical = match args[5].as_str() {
        "FIXED_LEN_BYTE_ARRAY" => "FIXED_LEN_BYTE_ARRAY (16)",
        name => name,
    };
    let schema = Arc::new(
        parse_message_type(&format!("message schema {{ {repetition} {physical} x; }}")).unwrap(),
    );
    let props = Arc::new(
        WriterProperties::builder()
            .set_writer_version(WriterVersion::PARQUET_2_0)
            .set_encoding(match args[6].as_str() {
                "plain" => Encoding::PLAIN,
                "length" => Encoding::DELTA_LENGTH_BYTE_ARRAY,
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
            .set_data_page_row_count_limit(page)
            .set_write_batch_size(page)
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
            .write_batch(&values, optional.then_some(levels.as_slice()), None)
            .unwrap();
        assert_eq!(written, values.len());
        column.close().unwrap();
        group.close().unwrap();
        file.into_inner().unwrap();
    })
}

pub fn run(args: &[String], input: Bytes, n: usize) -> Vec<u8> {
    match args[5].as_str() {
        "FLOAT" => run_typed::<FloatType>(args, input, n, std::mem::size_of_val, |v, out| {
            out.extend_from_slice(&v.to_le_bytes())
        }),
        "DOUBLE" => run_typed::<DoubleType>(args, input, n, std::mem::size_of_val, |v, out| {
            out.extend_from_slice(&v.to_le_bytes())
        }),
        "BYTE_ARRAY" => run_typed::<ByteArrayType>(
            args,
            input,
            n,
            |values| values.iter().map(|v| 4 + v.len()).sum(),
            |v, out| {
                out.extend_from_slice(&(v.len() as u32).to_le_bytes());
                out.extend_from_slice(v.data());
            },
        ),
        "FIXED_LEN_BYTE_ARRAY" => run_typed::<FixedLenByteArrayType>(
            args,
            input,
            n,
            |values| values.len() * 16,
            |v, out| out.extend_from_slice(v.data()),
        ),
        _ => panic!("unknown physical benchmark type"),
    }
}
