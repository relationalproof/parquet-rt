//! Flat INT64 columns with compact values and optional i16 definition levels.
//! The transport conversion and writer schema/config are outside the timer.
use super::*;

#[derive(Default)]
struct Flat {
    levels: Option<Vec<i16>>,
    values: Vec<i64>,
}

impl Flat {
    fn rows(&self) -> usize {
        self.levels.as_ref().map_or(self.values.len(), Vec::len)
    }

    fn parse(data: &[u8]) -> Self {
        let rows = u64::from_le_bytes(data[1..9].try_into().unwrap()) as usize;
        let start = if data[0] == 1 { 9 + 2 * rows } else { 9 };
        let levels = (data[0] == 1).then(|| {
            data[9..start]
                .chunks_exact(2)
                .map(|b| i16::from_le_bytes(b.try_into().unwrap()))
                .collect()
        });
        let values = data[start..]
            .chunks_exact(8)
            .map(|b| i64::from_le_bytes(b.try_into().unwrap()))
            .collect();
        let col = Self { levels, values };
        assert_eq!(col.rows(), rows);
        col
    }

    fn bytes(&self) -> Vec<u8> {
        let mut data = vec![self.levels.is_some() as u8];
        data.extend_from_slice(&(self.rows() as u64).to_le_bytes());
        if let Some(levels) = &self.levels {
            for d in levels {
                data.extend_from_slice(&d.to_le_bytes());
            }
        }
        for v in &self.values {
            data.extend_from_slice(&v.to_le_bytes());
        }
        data
    }
}

fn decode(data: Bytes, columns: &mut Vec<Flat>) {
    let file = SerializedFileReader::new(data).unwrap();
    let meta = file.metadata().file_metadata();
    let rows = meta.num_rows() as usize;
    let desc = meta.schema_descr();
    columns.resize_with(desc.num_columns(), Flat::default);
    for (i, out) in columns.iter_mut().enumerate() {
        assert_eq!(desc.column(i).max_rep_level(), 0);
        out.values.clear();
        out.values.reserve(rows);
        if desc.column(i).max_def_level() == 1 {
            let levels = out.levels.get_or_insert_with(Vec::new);
            levels.clear();
            levels.reserve(rows);
        } else {
            out.levels = None;
        }
    }
    for g in 0..file.num_row_groups() {
        let rg = file.get_row_group(g).unwrap();
        let count = rg.metadata().num_rows() as usize;
        for (i, out) in columns.iter_mut().enumerate() {
            let mut reader = get_typed_column_reader::<Int64Type>(rg.get_column_reader(i).unwrap());
            let (read, _, levels) = reader
                .read_records(count, out.levels.as_mut(), None, &mut out.values)
                .unwrap();
            assert_eq!((read, levels), (count, count));
        }
    }
    assert!(columns.iter().all(|col| col.rows() == rows));
}

fn encode(
    columns: &[Flat],
    group: usize,
    schema: Arc<Type>,
    config: Arc<WriterProperties>,
    out: &mut Vec<u8>,
) {
    let rows = columns[0].rows();
    out.clear();
    let bytes = rows * columns.len() * 8;
    out.reserve(bytes + bytes / 128 + 4096);
    let mut file = SerializedFileWriter::new(out, schema, config).unwrap();
    let mut positions = vec![0; columns.len()];
    for start in (0..rows).step_by(group) {
        let end = rows.min(start + group);
        let mut rg = file.next_row_group().unwrap();
        for (col, pos) in columns.iter().zip(&mut positions) {
            let levels = col.levels.as_ref().map(|d| &d[start..end]);
            let mut writer = rg.next_column().unwrap().unwrap();
            let values = if levels.is_some() {
                &col.values[*pos..]
            } else {
                &col.values[start..end]
            };
            *pos += writer
                .typed::<Int64Type>()
                .write_batch(values, levels, None)
                .unwrap();
            writer.close().unwrap();
        }
        rg.close().unwrap();
    }
    for (col, pos) in columns.iter().zip(positions) {
        assert_eq!(pos, col.values.len());
    }
    file.into_inner().unwrap();
}

pub fn run(args: &[String], input: Bytes, n: usize) -> Vec<u8> {
    let reuse = args[1].starts_with("flat-reuse-");
    let batch = args[1].contains("-batch-");
    if args[1].ends_with("-read") {
        let columns = timed_output(n, reuse, |out| decode(input.clone(), out));
        if !batch {
            assert_eq!(columns.len(), 1);
            return columns[0].bytes();
        }
        let mut bytes = Vec::new();
        for column in columns {
            let data = column.bytes();
            bytes.extend_from_slice(&(data.len() as u64).to_le_bytes());
            bytes.extend_from_slice(&data);
        }
        return bytes;
    }
    let mut columns = Vec::new();
    if batch {
        let mut rest = &input[..];
        while !rest.is_empty() {
            let len = u64::from_le_bytes(rest[..8].try_into().unwrap()) as usize;
            columns.push(Flat::parse(&rest[8..8 + len]));
            rest = &rest[8 + len..];
        }
    } else {
        columns.push(Flat::parse(&input));
    }
    let group = args[5].parse().unwrap();
    let page = args[6].parse().unwrap();
    let mut source = String::from("message schema {");
    for (i, col) in columns.iter().enumerate() {
        assert_eq!(col.rows(), columns[0].rows());
        let repetition = if col.levels.is_some() {
            "optional"
        } else {
            "required"
        };
        source.push_str(&format!(" {repetition} int64 c{i};"));
    }
    source.push_str(" }");
    let schema = Arc::new(parse_message_type(&source).unwrap());
    let codec = match args[8].as_str() {
        "none" => Compression::UNCOMPRESSED,
        "snappy" => Compression::SNAPPY,
        _ => panic!("invalid codec"),
    };
    let indexed = args[1].ends_with("v2-indexed-write");
    let version = if indexed || args[1].ends_with("v2-nocrc-write") {
        WriterVersion::PARQUET_2_0
    } else {
        WriterVersion::PARQUET_1_0
    };
    let encoding = match args[7].as_str() {
        "plain" | "dict" => Encoding::PLAIN,
        "delta" => Encoding::DELTA_BINARY_PACKED,
        "split" => Encoding::BYTE_STREAM_SPLIT,
        _ => panic!("invalid encoding"),
    };
    let config = Arc::new(
        WriterProperties::builder()
            .set_writer_version(version)
            .set_compression(codec)
            .set_dictionary_enabled(args[7] == "dict")
            // Match the compact writer at 65,536 INT64 keys.
            .set_dictionary_page_size_limit(65_536 * 8)
            .set_encoding(encoding)
            .set_statistics_enabled(if indexed {
                EnabledStatistics::Page
            } else {
                EnabledStatistics::None
            })
            .set_write_page_header_statistics(false)
            .set_offset_index_disabled(!indexed)
            .set_data_page_size_limit(usize::MAX)
            .set_data_page_row_count_limit(page)
            .set_write_batch_size(page)
            .set_max_row_group_row_count(Some(group))
            .build(),
    );
    timed_output(n, reuse, |out| {
        encode(&columns, group, schema.clone(), config.clone(), out)
    })
}
