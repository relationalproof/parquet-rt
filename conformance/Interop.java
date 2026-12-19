import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import org.apache.hadoop.conf.Configuration;
import org.apache.parquet.column.ParquetProperties;
import org.apache.parquet.example.data.Group;
import org.apache.parquet.example.data.simple.SimpleGroupFactory;
import org.apache.parquet.hadoop.ParquetReader;
import org.apache.parquet.hadoop.example.ExampleParquetWriter;
import org.apache.parquet.hadoop.example.GroupReadSupport;
import org.apache.parquet.hadoop.metadata.CompressionCodecName;
import org.apache.parquet.schema.MessageTypeParser;

// Exchange the same two column-major i64 vectors as the Rattle benchmark CLI.
public final class Interop {
    public static void main(String[] args) throws Exception {
        var conf = new Configuration();
        conf.set("fs.file.impl", "org.apache.hadoop.fs.RawLocalFileSystem");
        if (args[0].equals("compare")) {
            var a = new org.apache.hadoop.fs.Path(Path.of(args[1]).toUri());
            var b = new org.apache.hadoop.fs.Path(Path.of(args[2]).toUri());
            try (var original = ParquetReader.builder(new GroupReadSupport(), a).withConf(conf).build();
                 var rewritten = ParquetReader.builder(new GroupReadSupport(), b).withConf(conf).build()) {
                for (int row = 0; ; row++) {
                    Group x = original.read(), y = rewritten.read();
                    if (x == null && y == null) return;
                    if (x == null || y == null || !x.toString().equals(y.toString())) {
                        throw new AssertionError("group differs at row " + row + ": " + x + " vs " + y);
                    }
                }
            }
        }
        var folder = Path.of(args[1]);
        byte[] raw = Files.readAllBytes(folder.resolve("input.raw"));
        var values = ByteBuffer.wrap(raw).order(ByteOrder.LITTLE_ENDIAN);
        int rows = raw.length / 16;
        if (args[0].equals("write")) {
            var schema = MessageTypeParser.parseMessageType(
                "message schema { required int64 c0; required int64 c1; }");
            var groups = new SimpleGroupFactory(schema);
            var path = new org.apache.hadoop.fs.Path(folder.resolve("java.parquet").toUri());
            try (var writer = ExampleParquetWriter.builder(path).withConf(conf).withType(schema)
                    .withCompressionCodec(CompressionCodecName.UNCOMPRESSED)
                    .withDictionaryEncoding(false)
                    .withWriterVersion(ParquetProperties.WriterVersion.PARQUET_1_0).build()) {
                for (int i = 0; i < rows; i++) {
                    writer.write(groups.newGroup().append("c0", values.getLong(8 * i))
                            .append("c1", values.getLong(8 * (i + rows))));
                }
            }
        } else {
            for (String engine : java.util.Arrays.copyOfRange(args, 2, args.length)) {
                var path = new org.apache.hadoop.fs.Path(folder.resolve(engine + ".parquet").toUri());
                try (var reader = ParquetReader.builder(new GroupReadSupport(), path)
                        .withConf(conf).build()) {
                    for (int i = 0; i < rows; i++) {
                        Group g = reader.read();
                        if (g == null || g.getLong("c0", 0) != values.getLong(8 * i)
                                || g.getLong("c1", 0) != values.getLong(8 * (i + rows))) {
                            throw new AssertionError(engine + " differs at row " + i);
                        }
                    }
                    if (reader.read() != null) throw new AssertionError("extra row in " + engine);
                }
            }
        }
    }
}
