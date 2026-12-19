//! Low-level LIST<INT64> baseline. Both level streams use i16.
use super::*;

#[derive(Default)]
struct List {
    reps: Vec<i16>,
    defs: Vec<i16>,
    values: Vec<i64>,
}

impl List {
    fn parse(data: &[u8]) -> Self {
        let n = u64::from_le_bytes(data[..8].try_into().unwrap()) as usize;
        let levels = |start: usize| {
            data[start..start + 2 * n]
                .chunks_exact(2)
                .map(|b| i16::from_le_bytes(b.try_into().unwrap()))
                .collect()
        };
        Self {
            reps: levels(8),
            defs: levels(8 + 2 * n),
            values: data[8 + 4 * n..]
                .chunks_exact(8)
                .map(|v| i64::from_le_bytes(v.try_into().unwrap()))
                .collect(),
        }
    }

    fn bytes(&self) -> Vec<u8> {
        let mut bytes = (self.reps.len() as u64).to_le_bytes().to_vec();
        for d in self.reps.iter().chain(&self.defs) {
            bytes.extend_from_slice(&d.to_le_bytes());
        }
        for v in &self.values {
            bytes.extend_from_slice(&v.to_le_bytes());
        }
        bytes
    }

    fn decode(&mut self, data: Bytes) {
        let file = SerializedFileReader::new(data).unwrap();
        let meta = file.metadata();
        let n = meta
            .row_groups()
            .iter()
            .map(|rg| rg.column(0).num_values() as usize)
            .sum();
        self.reps.clear();
        self.defs.clear();
        self.values.clear();
        self.reps.reserve(n);
        self.defs.reserve(n);
        self.values.reserve(n);
        for g in 0..file.num_row_groups() {
            let rg = file.get_row_group(g).unwrap();
            let count = rg.metadata().num_rows() as usize;
            let mut reader = get_typed_column_reader::<Int64Type>(rg.get_column_reader(0).unwrap());
            let (read, _, levels) = reader
                .read_records(
                    count,
                    Some(&mut self.defs),
                    Some(&mut self.reps),
                    &mut self.values,
                )
                .unwrap();
            assert_eq!(
                (read, levels),
                (count, rg.metadata().column(0).num_values() as usize)
            );
        }
    }

    fn encode(
        &self,
        group: usize,
        schema: Arc<Type>,
        props: Arc<WriterProperties>,
        out: &mut Vec<u8>,
    ) {
        out.clear();
        out.reserve(self.values.len() * 8 + self.reps.len() / 2 + 4096);
        let mut file = SerializedFileWriter::new(out, schema, props).unwrap();
        let mut first = 0;
        let mut pos = 0;
        while first < self.reps.len() {
            let end = self.reps[first..]
                .iter()
                .enumerate()
                .filter(|(_, r)| **r == 0)
                .nth(group)
                .map_or(self.reps.len(), |(i, _)| first + i);
            let mut rg = file.next_row_group().unwrap();
            let mut col = rg.next_column().unwrap().unwrap();
            pos += col
                .typed::<Int64Type>()
                .write_batch(
                    &self.values[pos..],
                    Some(&self.defs[first..end]),
                    Some(&self.reps[first..end]),
                )
                .unwrap();
            col.close().unwrap();
            rg.close().unwrap();
            first = end;
        }
        assert_eq!(pos, self.values.len());
        file.into_inner().unwrap();
    }
}

pub fn run(args: &[String], input: Bytes, n: usize) -> Vec<u8> {
    let reuse = args[1].starts_with("list-reuse-");
    if args[1].ends_with("-read") {
        return timed_output(n, reuse, |out: &mut List| out.decode(input.clone())).bytes();
    }
    let col = List::parse(&input);
    let group = args[5].parse().unwrap();
    assert!(group > 0);
    assert_eq!(args[5], args[6]); // Benchmark a single data page per group.
    let version = if args[1].ends_with("v2-nocrc-write") {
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
    let schema = Arc::new(parse_message_type("message schema { optional group c0 (LIST) { repeated group list { optional int64 element; } } }").unwrap());
    let codec = match args[8].as_str() {
        "none" => Compression::UNCOMPRESSED,
        "snappy" => Compression::SNAPPY,
        _ => panic!("invalid codec"),
    };
    let config = Arc::new(
        WriterProperties::builder()
            .set_writer_version(version)
            .set_compression(codec)
            .set_dictionary_enabled(args[7] == "dict")
            .set_encoding(encoding)
            .set_statistics_enabled(EnabledStatistics::None)
            .set_offset_index_disabled(true)
            .set_data_page_size_limit(usize::MAX)
            .set_data_page_row_count_limit(group)
            .set_write_batch_size(col.reps.len().max(1))
            .set_max_row_group_row_count(Some(group))
            .build(),
    );
    timed_output(n, reuse, |out| {
        col.encode(group, schema.clone(), config.clone(), out)
    })
}
