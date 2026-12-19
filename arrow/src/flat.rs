//! One INT64 leaf with compact values and optional i16 definition levels.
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

fn decode(data: Bytes, out: &mut Flat) {
    let file = SerializedFileReader::new(data).unwrap();
    let meta = file.metadata().file_metadata();
    let rows = meta.num_rows() as usize;
    let desc = meta.schema_descr();
    assert_eq!(desc.num_columns(), 1);
    assert_eq!(desc.column(0).max_rep_level(), 0);
    out.values.clear();
    out.values.reserve(rows);
    if desc.column(0).max_def_level() == 1 {
        let levels = out.levels.get_or_insert_with(Vec::new);
        levels.clear();
        levels.reserve(rows);
    } else {
        out.levels = None;
    }
    for g in 0..file.num_row_groups() {
        let rg = file.get_row_group(g).unwrap();
        let count = rg.metadata().num_rows() as usize;
        let mut reader = get_typed_column_reader::<Int64Type>(rg.get_column_reader(0).unwrap());
        let (read, _, levels) = reader
            .read_records(count, out.levels.as_mut(), None, &mut out.values)
            .unwrap();
        assert_eq!((read, levels), (count, count));
    }
    assert_eq!(out.rows(), rows);
}

fn encode(
    col: &Flat,
    group: usize,
    schema: Arc<Type>,
    config: Arc<WriterProperties>,
    out: &mut Vec<u8>,
) {
    let rows = col.rows();
    out.clear();
    let bytes = rows * 8;
    out.reserve(bytes + bytes / 128 + 4096);
    let mut file = SerializedFileWriter::new(out, schema, config).unwrap();
    let mut pos = 0;
    for start in (0..rows).step_by(group) {
        let end = rows.min(start + group);
        let levels = col.levels.as_ref().map(|d| &d[start..end]);
        let mut rg = file.next_row_group().unwrap();
        let mut writer = rg.next_column().unwrap().unwrap();
        let values = if levels.is_some() {
            &col.values[pos..]
        } else {
            &col.values[start..end]
        };
        let n = writer
            .typed::<Int64Type>()
            .write_batch(values, levels, None)
            .unwrap();
        pos += n;
        writer.close().unwrap();
        rg.close().unwrap();
    }
    assert_eq!(pos, col.values.len());
    file.into_inner().unwrap();
}

pub fn run(args: &[String], input: Bytes, n: usize) -> Vec<u8> {
    let reuse = args[1].starts_with("flat-reuse-");
    if args[1].ends_with("-read") {
        return timed_output(n, reuse, |out| decode(input.clone(), out)).bytes();
    }
    let col = Flat::parse(&input);
    let group = args[5].parse().unwrap();
    let page = args[6].parse().unwrap();
    let repetition = if col.levels.is_some() {
        "optional"
    } else {
        "required"
    };
    let schema = Arc::new(
        parse_message_type(&format!("message schema {{ {repetition} int64 c0; }}")).unwrap(),
    );
    let codec = match args[8].as_str() {
        "none" => Compression::UNCOMPRESSED,
        "snappy" => Compression::SNAPPY,
        _ => panic!("invalid codec"),
    };
    let config = Arc::new(
        WriterProperties::builder()
            .set_writer_version(WriterVersion::PARQUET_1_0)
            .set_compression(codec)
            .set_dictionary_enabled(args[7] == "dict")
            .set_encoding(Encoding::PLAIN)
            .set_statistics_enabled(EnabledStatistics::None)
            .set_offset_index_disabled(true)
            .set_data_page_size_limit(usize::MAX)
            .set_data_page_row_count_limit(page)
            .set_write_batch_size(page)
            .set_max_row_group_row_count(Some(group))
            .build(),
    );
    timed_output(n, reuse, |out| {
        encode(&col, group, schema.clone(), config.clone(), out)
    })
}
