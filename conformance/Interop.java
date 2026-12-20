import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import org.apache.parquet.crypto.FileDecryptionProperties;
import org.apache.parquet.crypto.keytools.KeyToolkit;
import org.apache.parquet.crypto.keytools.KmsClient;
import org.apache.parquet.crypto.keytools.PropertiesDrivenCryptoFactory;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import org.apache.hadoop.conf.Configuration;
import org.apache.parquet.column.ParquetProperties;
import org.apache.parquet.example.data.Group;
import org.apache.parquet.example.data.simple.SimpleGroupFactory;
import org.apache.parquet.hadoop.ParquetReader;
import org.apache.parquet.hadoop.ParquetFileReader;
import org.apache.parquet.hadoop.util.HadoopInputFile;
import org.apache.parquet.ParquetReadOptions;
import org.apache.parquet.hadoop.example.ExampleParquetWriter;
import org.apache.parquet.hadoop.example.GroupReadSupport;
import org.apache.parquet.hadoop.metadata.CompressionCodecName;
import org.apache.parquet.schema.MessageTypeParser;

// Exchange the same two column-major i64 vectors as the Rattle benchmark CLI.
public final class Interop {
    // Apache parquet-testing/data/README.md public fixture keys.
    public static final class TestKms implements KmsClient {
        public void initialize(Configuration conf, String instance, String url, String token) {}
        public String wrapKey(byte[] data, String id) { throw new UnsupportedOperationException(); }
        public byte[] unwrapKey(String key, String id) {
            byte[] aad = id.getBytes(StandardCharsets.US_ASCII);
            return KeyToolkit.decryptKeyLocally(key, fixtureKey(id, false), aad);
        }
    }

    static byte[] fixtureKey(String name, boolean wide) {
        String key;
        if (name.equals("kf")) {
            key = wide ? "01234567890123456789012345678901" : "0123456789012345";
        } else if (wide && name.matches("kc[1-8]")) {
            key = "1234567890123456789012345678901" + (name.charAt(2) - '0' + 1);
        } else if (!wide && (name.equals("kc1") || name.equals("kc2"))) {
            key = name.equals("kc1") ? "1234567890123450" : "1234567890123451";
        } else {
            throw new IllegalArgumentException("unknown fixture key");
        }
        return key.getBytes(StandardCharsets.US_ASCII);
    }

    static FileDecryptionProperties fixtureKeys(Path path) {
        if (path.getFileName().toString().equals("external_key_material_java.parquet.encrypted")) {
            var config = new Configuration();
            config.setClass(KeyToolkit.KMS_CLIENT_CLASS_PROPERTY_NAME, TestKms.class, KmsClient.class);
            return new PropertiesDrivenCryptoFactory().getFileDecryptionProperties(
                    config, new org.apache.hadoop.fs.Path(path.toUri()));
        }
        boolean wide = path.getParent().endsWith("aes256");
        var keys = FileDecryptionProperties.builder().withKeyRetriever(
                id -> fixtureKey(new String(id, StandardCharsets.US_ASCII), wide));
        if (path.getFileName().toString().contains("_aad")) {
            keys.withAADPrefix("tester".getBytes(StandardCharsets.US_ASCII));
        }
        return keys.build();
    }

    // Compare repeated groups recursively and preserve all binary and floating-point bits.
    static boolean same(Group x, Group y) {
        if (!x.getType().equals(y.getType())) return false;
        for (int f = 0; f < x.getType().getFieldCount(); f++) {
            int count = x.getFieldRepetitionCount(f);
            if (count != y.getFieldRepetitionCount(f)) return false;
            var type = x.getType().getType(f);
            for (int i = 0; i < count; i++) {
                if (!type.isPrimitive()) {
                    if (!same(x.getGroup(f, i), y.getGroup(f, i))) return false;
                    continue;
                }
                boolean equal = switch (type.asPrimitiveType().getPrimitiveTypeName()) {
                    case BOOLEAN -> x.getBoolean(f, i) == y.getBoolean(f, i);
                    case INT32 -> x.getInteger(f, i) == y.getInteger(f, i);
                    case INT64 -> x.getLong(f, i) == y.getLong(f, i);
                    case FLOAT -> Float.floatToRawIntBits(x.getFloat(f, i)) == Float.floatToRawIntBits(y.getFloat(f, i));
                    case DOUBLE -> Double.doubleToRawLongBits(x.getDouble(f, i)) == Double.doubleToRawLongBits(y.getDouble(f, i));
                    case INT96 -> x.getInt96(f, i).equals(y.getInt96(f, i));
                    case BINARY, FIXED_LEN_BYTE_ARRAY -> x.getBinary(f, i).equals(y.getBinary(f, i));
                };
                if (!equal) return false;
            }
        }
        return true;
    }

    static void compareAux(Configuration conf, Path sealed, Path plain) throws Exception {
        var options = ParquetReadOptions.builder().withDecryption(fixtureKeys(sealed)).build();
        var encrypted = HadoopInputFile.fromPath(new org.apache.hadoop.fs.Path(sealed.toUri()), conf);
        var reference = HadoopInputFile.fromPath(new org.apache.hadoop.fs.Path(plain.toUri()), conf);
        try (var a = ParquetFileReader.open(encrypted, options);
             var b = ParquetFileReader.open(reference)) {
            int filters = 0;
            for (int g = 0; g < b.getRowGroups().size(); g++) {
                var cols = b.getRowGroups().get(g).getColumns();
                for (int i = 0; i < cols.size(); i++) {
                    var x = a.getRowGroups().get(g).getColumns().get(i);
                    var y = cols.get(i);
                    var left = a.readColumnIndex(x);
                    var right = b.readColumnIndex(y);
                    if (!left.getMinValues().equals(right.getMinValues())
                            || !left.getMaxValues().equals(right.getMaxValues())
                            || !left.getNullPages().equals(right.getNullPages())) {
                        throw new AssertionError("column index mismatch");
                    }
                    var loc = a.readOffsetIndex(x);
                    var expected = b.readOffsetIndex(y);
                    if (loc.getPageCount() != expected.getPageCount()) throw new AssertionError("page count");
                    long next = x.getFirstDataPageOffset();
                    for (int j = 0; j < loc.getPageCount(); j++) {
                        if (loc.getOffset(j) != next || loc.getFirstRowIndex(j) != expected.getFirstRowIndex(j)) {
                            throw new AssertionError("wrong page location");
                        }
                        next += loc.getCompressedPageSize(j);
                    }
                    if (next != x.getStartingPos() + x.getTotalSize()) throw new AssertionError("wrong extent");
                    if (y.getBloomFilterOffset() > 0) {
                        var actual = new java.io.ByteArrayOutputStream();
                        var wanted = new java.io.ByteArrayOutputStream();
                        a.readBloomFilter(x).writeTo(actual);
                        b.readBloomFilter(y).writeTo(wanted);
                        if (!java.util.Arrays.equals(actual.toByteArray(), wanted.toByteArray())) {
                            throw new AssertionError("Bloom bitset mismatch");
                        }
                        filters++;
                    }
                }
            }
            if (filters == 0) throw new AssertionError("no Bloom filters");
        }
    }

    public static void main(String[] args) throws Exception {
        var conf = new Configuration();
        conf.set("fs.file.impl", "org.apache.hadoop.fs.RawLocalFileSystem");
        if (args[0].equals("crypto-aux")) {
            for (int i = 1; i < args.length; i += 2) compareAux(conf, Path.of(args[i]), Path.of(args[i+1]));
            return;
        }
        if (args[0].equals("compare") || args[0].equals("crypto")) {
            for (int pair = 1; pair < args.length; pair += 2) {
                var a = new org.apache.hadoop.fs.Path(Path.of(args[pair]).toUri());
                var b = new org.apache.hadoop.fs.Path(Path.of(args[pair+1]).toUri());
                var reader = ParquetReader.builder(new GroupReadSupport(), a).withConf(conf);
                if (args[0].equals("crypto")) reader.withDecryption(fixtureKeys(Path.of(args[pair])));
                try (var original = reader.build();
                     var rewritten = ParquetReader.builder(new GroupReadSupport(), b).withConf(conf).build()) {
                    for (int row = 0; ; row++) {
                        Group x = original.read(), y = rewritten.read();
                        if (x == null && y == null) break;
                        if (x == null || y == null || !same(x, y)) {
                            throw new AssertionError("group differs at row " + row + ": " + x + " vs " + y);
                        }
                    }
                }
            }
            return;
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
