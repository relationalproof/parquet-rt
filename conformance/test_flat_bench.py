"""Guard the compact-column benchmark against missing or mislabeled timings."""
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bench
from perf import flat
from conformance.test_list import transport


class FlatBench(unittest.TestCase):
    def test_flat_acceptance(self):
        rows = [flat.HEADER]
        for name, (opt, enc, codec) in flat.CASES.items():
            for profile in flat.PROFILES:
                for engine in flat.ENGINES:
                    for op in ("read", "write"):
                        # Include one tie. Warmups must not change the verdict.
                        tie = name == "nullable" and profile == "reuse" and op == "write"
                        for i in range(bench.ROUNDS):
                            ns = 10 if engine == "rattle" or tie else 20
                            rows.append([name, int(opt), enc, codec, flat.ROWS, flat.GROUP, flat.PAGE,
                                         0, "CPU", profile, engine, flat.command(profile, op), 100, i,
                                         *([500] * bench.WARMUP), *([ns] * bench.SAMPLES)])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "raw.csv"

            def check(data):
                with path.open("w", newline="") as dst:
                    csv.writer(dst).writerows(data)
                return flat.report(path, "test")

            self.assertEqual(check(rows)[1], 1)
            for invalid in (rows[:-1], rows + [rows[-1]]):
                with self.assertRaises(ValueError):
                    check(invalid)
            for field, value in [("cpu", 1), ("file_bytes", 101), ("command", "flat-reuse-read"),
                                 ("sample_0_ns", 0), ("codec", "snappy"), ("page_rows", 10)]:
                changed = rows[1].copy()
                changed[flat.HEADER.index(field)] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    check([rows[0], changed, *rows[2:]])

    @patch.object(flat, "ROWS", 2048)
    def test_flat_v2_inputs(self):
        cases = flat.cases_for(False, False, flat_v2=True)
        self.assertEqual(len(cases), 32)
        for kind in ("required", "nullable"):
            def values(label):
                return flat.fixture(f"{kind} {label}")

            raw = values("PLAIN random none")
            self.assertEqual(None in raw, kind == "nullable")
            self.assertEqual(raw, values("split random snappy"))
            self.assertEqual(raw, values("delta random none"))
            self.assertEqual(values("dict random snappy"),
                             [None if v is None else v % 64 - 32 for v in raw])
            periodic = values("PLAIN periodic snappy")
            self.assertEqual([v is None for v in periodic], [v is None for v in raw])
            dense = [v for v in periodic if v is not None]
            self.assertEqual(dense, [i % 256 for i in range(len(dense))])
            increasing = [v for v in values("delta increasing none") if v is not None]
            self.assertTrue(all(1 <= b-a <= 16 for a, b in zip([0]+increasing, increasing)))
        for name in cases:
            self.assertEqual(flat.command("reuse", "write", name=name), "flat-reuse-v2-nocrc-write")
            self.assertEqual(flat.command("reuse", "read", name=name), "flat-reuse-read")

    @patch.object(flat, "ROWS", 4096)
    def test_indexed_list_inputs(self):
        cases = flat.cases_for(False, flat.INDEXED)
        self.assertEqual(len(cases), 16)
        for name, (_, enc, codec) in cases.items():
            width, rows, group, page = flat.dimensions(name)
            values = flat.fixture(name)
            self.assertEqual((width, len(values), rows, group), (1, rows, 4*group, 8*page))
            other = name.rsplit(" ", 1)[0] + (" none" if codec == "snappy" else " snappy")
            self.assertEqual(values, flat.fixture(other))
            self.assertTrue(flat.is_v2(flat.INDEXED, name))
            self.assertEqual(flat.command("reuse", "write", lists=flat.INDEXED, name=name),
                             "list-reuse-v2-indexed-write")
            self.assertEqual(flat.command("default", "read", lists=flat.INDEXED, name=name), "list-read")
            dense = [v for row in values for v in row or [] if v is not None]
            if enc == "dict":
                self.assertTrue(all(-32 <= v < 32 for v in dense))
            if enc == "delta":
                self.assertTrue(all(1 <= b-a <= 16 for a, b in zip([0]+dense, dense)))

    def test_published_indexed_lists(self):
        revision = "834ff086cc5a79e516849206e03c6527ecc2fcb7"
        runs = []
        for name, expected in (("list-indexed", 0), ("list-indexed-repeat", 0)):
            path = bench.ROOT / "results" / (name + ".csv")
            runs.append(flat._load(path, False, flat.INDEXED, False, False))
            report, losses = flat.report(path, revision, lists=flat.INDEXED)
            self.assertEqual(report, (bench.ROOT / "reports" / (name + ".md")).read_text())
            self.assertEqual(losses, expected)
            with self.assertRaises(ValueError):
                flat.load(path, lists=flat.V2_SNAPPY)
        self.assertEqual(runs[0][1:], runs[1][1:])
        self.assertNotEqual(runs[0][0], runs[1][0])

    @patch.object(flat, "ROWS", 8192)
    @patch.object(flat, "GROUP", 2048)
    @patch.object(flat, "PAGE", 256)
    def test_flat_indexed_inputs(self):
        cases = flat.cases_for(False, False, flat_v2=flat.FLAT_INDEXED)
        self.assertEqual(len(cases), 24)
        for name, (optional, enc, codec) in cases.items():
            width, rows, group, page = flat.dimensions(name)
            values = flat.fixture(name)
            self.assertEqual((width*rows, rows, group), (len(values), group*4, page*8))
            other = name.rsplit(" ", 1)[0] + (" none" if codec == "snappy" else " snappy")
            self.assertEqual(values, flat.fixture(other))
            for i in range(width):
                self.assertEqual(None in values[i*rows:(i+1)*rows], bool(i%2 if optional == -1 else optional))
            suffix = "batch-" if optional == -1 else ""
            self.assertEqual(flat.command("reuse", "write", name=name), f"flat-reuse-{suffix}v2-indexed-write")
            self.assertEqual(flat.command("default", "read", name=name), f"flat-{suffix}read")
            if enc == "plain":
                self.assertEqual(values, flat.fixture(name.replace("PLAIN", "split")))

    def test_published_indexed_columns(self):
        revision = "bd29bc909990951c7f4099f045aeacbd785a3ba4"
        runs = []
        for name, expected in (("flat-indexed", 0), ("flat-indexed-repeat", 0)):
            path = bench.ROOT / "results" / (name + ".csv")
            runs.append(flat._load(path, False, False, False, flat.FLAT_INDEXED))
            report, losses = flat.report(path, revision, flat_v2=flat.FLAT_INDEXED)
            self.assertEqual(report, (bench.ROOT / "reports" / (name + ".md")).read_text())
            self.assertEqual(losses, expected)
            with self.assertRaises(ValueError):
                flat.load(path, flat_v2=True)
        self.assertEqual(runs[0][1:], runs[1][1:])
        self.assertNotEqual(runs[0][0], runs[1][0])

    def test_published_flat_samples(self):
        root = Path(__file__).resolve().parents[1]
        revision = "06f29e1ddac991c04e02a18d8b93980e891f1b0c"
        expected, _ = flat.report(root / "results/flat.csv", revision)
        self.assertEqual((root / "reports/flat.md").read_text(), expected)

    def test_batch_shapes(self):
        self.assertEqual(len(flat.BATCHES), 8)
        for name in flat.BATCHES:
            width, rows, group, page = flat.dimensions(name)
            self.assertIn(width, (2, 8, 32, 128))
            self.assertEqual(width*rows, 262144)
            self.assertEqual(width*(rows//group), 128)
            self.assertEqual(width*(rows//page), 512)
        root = Path(__file__).resolve().parents[1]
        with self.assertRaisesRegex(ValueError, "header"):
            flat.load(root / "results/flat.csv", batch=True)

    def test_published_nullable_samples(self):
        root = Path(__file__).resolve().parents[1]
        revision = "4976c148b11b39dffb708d636682635bb74d5db8"
        path = root / "results/nullable.csv"
        expected, _ = flat.report(path, revision, batch=True)
        self.assertEqual((root / "reports/nullable.md").read_text(), expected)
        with self.assertRaisesRegex(ValueError, "header"):
            flat.load(path)
        with tempfile.TemporaryDirectory() as d:
            rows = list(csv.reader(path.read_text().splitlines()))
            rows[1][0] = "128"
            changed = Path(d) / "raw.csv"
            with changed.open("w", newline="") as f:
                csv.writer(f).writerows(rows)
            with self.assertRaisesRegex(ValueError, "invalid sample"):
                flat.load(changed, batch=True)

    def test_published_list_samples(self):
        root = Path(__file__).resolve().parents[1]
        revision = "25e54cf4f0534fbfe78ef903e5b06cd1df37c67b"
        path = root / "results/lists.csv"
        expected, losses = flat.report(path, revision, lists=True)
        self.assertEqual((root / "reports/lists.md").read_text(), expected)
        self.assertEqual(losses, 0)
        with self.assertRaisesRegex(ValueError, "invalid sample"):
            flat.load(path)
        with tempfile.TemporaryDirectory() as d:
            rows = list(csv.reader(path.read_text().splitlines()))
            changed = Path(d) / "raw.csv"
            for field, value in [("page_rows", "8192"), ("command", "flat-read"), ("sample_0_ns", "0")]:
                row = rows[1].copy()
                row[rows[0].index(field)] = value
                with changed.open("w", newline="") as f:
                    csv.writer(f).writerows([rows[0], row, *rows[2:]])
                with self.assertRaises(ValueError):
                    flat.load(changed, lists=True)

    def test_list_codec_inputs(self):
        self.assertEqual(len(flat.LIST_CODECS), 12)
        for label in flat.LIST_LENGTHS:
            names = [f"{label} / {kind}" for kind in ("PLAIN", "PLAIN Snappy", "dict", "dict Snappy")]
            for name in names:
                self.assertEqual(flat.dimensions(name), flat.dimensions(label))
        # Verify level equality across all four encodings on one full input.
        label = next(reversed(flat.LIST_LENGTHS))
        plain = flat.fixture(f"{label} / PLAIN")
        self.assertEqual(plain, flat.fixture(f"{label} / PLAIN Snappy"))
        encoded = flat.fixture(f"{label} / dict")
        self.assertEqual(encoded, flat.fixture(f"{label} / dict Snappy"))
        expected = [[None if v is None else (v & 63) - 32 for v in r] if r else r for r in plain]
        self.assertEqual(expected, encoded)
        self.assertEqual({v for r in encoded if r for v in r if v is not None}, set(range(-32, 32)))

    def test_published_list_codec_samples(self):
        root = Path(__file__).resolve().parents[1]
        revision = "86b49b4e691b721319f4fa3c7c65af25d5983948"
        path = root / "results/list-codecs.csv"
        expected, _ = flat.report(path, revision, lists="codecs")
        self.assertEqual((root / "reports/list-codecs.md").read_text(), expected)
        with self.assertRaisesRegex(ValueError, "invalid sample"):
            flat.load(path, lists=True)
        with self.assertRaisesRegex(ValueError, "invalid sample"):
            flat.load(root / "results/lists.csv", lists="codecs")
        with tempfile.TemporaryDirectory() as d:
            rows = list(csv.reader(path.read_text().splitlines()))
            changed = Path(d) / "raw.csv"
            self.assertEqual(len(rows), 1 + 96 * 2 * bench.ROUNDS)
            for field, value in [("codec", "snappy"), ("encoding", "dict"), ("command", "list-reuse-read")]:
                row = rows[1].copy()
                row[rows[0].index(field)] = value
                with changed.open("w", newline="") as f:
                    csv.writer(f).writerows([rows[0], row, *rows[2:]])
                with self.assertRaises(ValueError):
                    flat.load(changed, lists="codecs")

    def test_v2_list_inputs(self):
        self.assertEqual(len(flat.LIST_V2), 15)
        self.assertEqual(flat.command("reuse", "write", lists="v2"), "list-reuse-v2-nocrc-write")
        self.assertEqual(flat.command("default", "read", lists="v2"), "list-read")
        label = next(reversed(flat.LIST_LENGTHS))
        plain = flat.fixture(label)
        for kind in ("PLAIN", "split", "delta random"):
            self.assertEqual(flat.fixture(f"{label} / V2 {kind}"), plain)
        increasing = flat.fixture(f"{label} / V2 delta increasing")
        level_bytes = 8 + 4 * sum(len(r) if r else 1 for r in plain)
        self.assertEqual(transport(increasing)[:level_bytes], transport(plain)[:level_bytes])
        nums = [v for row in increasing if row for v in row if v is not None]
        self.assertEqual({b-a for a, b in zip(nums, nums[1:])}, set(range(1, 17)))

    def test_published_list_v2_samples(self):
        root = Path(__file__).resolve().parents[1]
        path = root / "results/list-v2.csv"
        revision = "51ae97c0764fc080450ff6e31b5c492b545a9414"
        expected, losses = flat.report(path, revision, lists="v2")
        self.assertEqual((root / "reports/list-v2.md").read_text(), expected)
        self.assertEqual(losses, 0)
        with self.assertRaises(ValueError):
            flat.load(path, lists="codecs")
        with tempfile.TemporaryDirectory() as d:
            rows = list(csv.reader(path.read_text().splitlines()))
            self.assertEqual(len(rows), 1 + 120 * 2 * bench.ROUNDS)
            changed = Path(d) / "raw.csv"
            for field, value in [("codec", "snappy"), ("encoding", "split"), ("page_rows", "1")]:
                row = rows[1].copy()
                row[rows[0].index(field)] = value
                with changed.open("w", newline="") as f:
                    csv.writer(f).writerows([rows[0], row, *rows[2:]])
                with self.assertRaises(ValueError):
                    flat.load(changed, lists="v2")

    def test_snappy_v2_inputs(self):
        mode = flat.V2_SNAPPY
        cases = flat.cases_for(False, mode)
        self.assertEqual(len(cases), 27)
        self.assertEqual(flat.command("reuse", "write", lists=mode), "list-reuse-v2-nocrc-write")
        self.assertEqual(flat.command("default", "read", lists=mode), "list-read")
        for name, (opt, enc, _) in flat.LIST_V2.items():
            self.assertEqual(cases[name], (opt, enc, "snappy"))
        for label in flat.LIST_LENGTHS:
            original = flat.fixture(label)
            n = 8 + 4 * sum(len(r) if r else 1 for r in original)
            levels = transport(original)[:n]
            for kind in ("PLAIN", "dict", "delta", "split"):
                name = f"{label} / V2 {kind} periodic"
                self.assertEqual(flat.dimensions(name), flat.dimensions(label))
                self.assertEqual(cases[name], (True, kind.lower(), "snappy"))
                values = flat.fixture(name)
                self.assertEqual(transport(values)[:n], levels)
                period = 64 if kind == "dict" else 256
                nums = [v for row in values if row for v in row if v is not None]
                self.assertEqual(nums, [i % period for i in range(len(nums))])

    def test_published_snappy_v2(self):
        root = Path(__file__).resolve().parents[1]
        path = root / "results/list-v2-snappy.csv"
        revision = "51ae97c0764fc080450ff6e31b5c492b545a9414"
        expected, losses = flat.report(path, revision, lists=flat.V2_SNAPPY)
        self.assertEqual((root / "reports/list-v2-snappy.md").read_text(), expected)
        self.assertEqual(losses, 0)
        with self.assertRaisesRegex(ValueError, "header"):
            flat.load(path, lists="v2")
        with tempfile.TemporaryDirectory() as d:
            rows = list(csv.reader(path.read_text().splitlines()))
            self.assertEqual(len(rows), 1 + 216 * 2 * bench.ROUNDS)
            changed = Path(d) / "raw.csv"
            for field, value in [("codec", "none"), ("compressed_data_pages", "-1"),
                                 ("compressed_data_pages", "5"), ("command", "list-write")]:
                row = rows[1].copy()
                row[rows[0].index(field)] = value
                with changed.open("w", newline="") as f:
                    csv.writer(f).writerows([rows[0], row, *rows[2:]])
                with self.assertRaises(ValueError):
                    flat.load(changed, lists=flat.V2_SNAPPY)
            for periodic in (False, True):
                with changed.open("w", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(rows[0])
                    for index, row in enumerate(rows[1:]):
                        # Change every periodic page count, or only one read
                        # of the same file. Each should fail independently.
                        if (row[1].endswith(" periodic") if periodic else index == 0):
                            row = ["3", *row[1:]]
                        writer.writerow(row)
                with self.assertRaisesRegex(ValueError, "compressed page count"):
                    flat.load(changed, lists=flat.V2_SNAPPY)

    def test_fallback_layout(self):
        from conformance.test_flat import layout, transport
        from conformance.test_matrix import PQR, RS, run

        self.assertEqual(len(flat.cases_for(False, False, fallback=True)), 8)
        name = "nullable random snappy"
        _, rows, group, page = flat.dimensions(name)
        values = flat.fixture(name)
        self.assertEqual(len(values), rows)
        for start in range(0, rows, group):
            part = values[start:start+group]
            prefix = set(part[:12*page]) - {None}
            self.assertEqual(len(prefix), 65536)
            self.assertNotIn(part[12*page], prefix)
            self.assertTrue(set(part[-page:]) <= prefix)
        with tempfile.TemporaryDirectory() as d:
            src, dst, back = [Path(d)/n for n in ("input", "file", "back")]
            src.write_bytes(transport(values, True))
            for writer in (PQR, RS):
                run(writer, "flat-write", src, dst, "1", str(group), str(page), "dict", "snappy")
                data = dst.read_bytes()
                args = data, rows, True, group, page, "dict", "snappy"
                layout(*args, prefix=lambda g, i: (12, 65536))
                for mismatch in [(11, 65536), (13, 65536), (12, 65535), (0, 0)]:
                    with self.assertRaises(ValueError):
                        layout(*args, prefix=lambda g, i: mismatch)
                for reader in (PQR, RS):
                    run(reader, "flat-read", dst, back, "1")
                    self.assertEqual(back.read_bytes(), src.read_bytes())

    def test_published_flat_fallback(self):
        root = Path(__file__).resolve().parents[1]
        revision = "70b50f4bd44d86cd338df254319562e1aaace763"
        path = root / "results/flat-fallback.csv"
        expected, losses = flat.report(path, revision, fallback=True)
        self.assertEqual((root/"reports/flat-fallback.md").read_text(), expected)
        self.assertEqual(losses, 0)
        with self.assertRaises(ValueError):
            flat.load(path)
        with tempfile.TemporaryDirectory() as d:
            rows = list(csv.reader(path.read_text().splitlines()))
            self.assertEqual(len(rows), 1 + 64 * 2 * bench.ROUNDS)
            changed = Path(d) / "raw.csv"
            for field, value in [("encoding", "plain"), ("group_rows", "65536"),
                                 ("page_rows", "16384"), ("optional", "1")]:
                row = rows[1].copy()
                row[rows[0].index(field)] = value
                with changed.open("w", newline="") as f:
                    csv.writer(f).writerows([rows[0], row, *rows[2:]])
                with self.assertRaises(ValueError):
                    flat.load(changed, fallback=True)

    def test_mixed_list_pages(self):
        from conformance import test_list
        from conformance.test_matrix import PQR, RS, run

        mode = flat.MIXED_LIST
        self.assertEqual(len(flat.cases_for(False, mode)), 24)
        for shape, page in flat.LIST_PAGE_ROWS.items():
            name = f"{shape} V1 random none"
            rows = flat.fixture(name)
            self.assertEqual(flat.dimensions(name), (1, len(rows), 16*page, page))
            self.assertEqual(rows, flat.fixture(f"{shape} V2 random snappy"))
            for start in range(0, len(rows), page):
                batch = rows[start:start+page]
                self.assertIn(None, batch)
                self.assertIn([], batch)
                values = [v for row in batch if row for v in row]
                self.assertEqual((len(values), values.count(None)), (10240, 2048))
        with tempfile.TemporaryDirectory() as d:
            src, dst, back = [Path(d)/n for n in ("input", "file", "back")]
            src.write_bytes(transport(rows))
            args = 16*page, page, "dict", "snappy"
            for version in ("V1", "V2"):
                name = f"long {version} random snappy"
                cmd = flat.command("reuse", "write", lists=mode, name=name)
                for writer in (PQR, RS):
                    run(writer, cmd, src, dst, "1", *map(str, args))
                    data = dst.read_bytes()
                    test_list.layout(data, rows, *args, v2=version=="V2", prefix=(12, 65536))
                    for mismatch in [(11, 65536), (13, 65536), (12, 65535)]:
                        with self.assertRaises(ValueError):
                            test_list.layout(data, rows, *args, v2=version=="V2", prefix=mismatch)
                    for reader in (PQR, RS):
                        run(reader, "list-read", dst, back, "1")
                        self.assertEqual(src.read_bytes(), back.read_bytes())

    def test_published_mixed_lists(self):
        root = Path(__file__).resolve().parents[1]
        revision = "c055493d50e21849660ad154d92f6efd38457127"
        path = root / "results/list-fallback.csv"
        expected, losses = flat.report(path, revision, lists=flat.MIXED_LIST)
        self.assertEqual((root / "reports/list-fallback.md").read_text(), expected)
        self.assertEqual(losses, 0)
        with self.assertRaises(ValueError):
            flat.load(path, lists=flat.V2_SNAPPY)
        with tempfile.TemporaryDirectory() as d:
            rows = list(csv.reader(path.read_text().splitlines()))
            self.assertEqual(len(rows), 1 + 192 * 2 * bench.ROUNDS)
            changed = Path(d) / "raw.csv"
            for name, field, value in [
                ("short V1 ordered none", "compressed_data_pages", "1"),
                ("long V1 random snappy", "compressed_data_pages", "31"),
                ("medium V2 ordered snappy", "compressed_data_pages", "33"),
                ("short V2 random snappy", "command", "list-write"),
                ("medium V1 random none", "page_rows", "4096"),
                ("long V1 ordered none", "encoding", "plain"),
            ]:
                i = next(i for i, row in enumerate(rows) if row[rows[0].index("case")] == name
                         and row[rows[0].index("command")].endswith("write"))
                row = rows[i].copy()
                row[rows[0].index(field)] = value
                with changed.open("w", newline="") as f:
                    csv.writer(f).writerows([*rows[:i], row, *rows[i+1:]])
                with self.subTest(name=name, field=field), self.assertRaises(ValueError):
                    flat.load(changed, lists=flat.MIXED_LIST)

    def test_published_flat_v2(self):
        root = Path(__file__).resolve().parents[1]
        revision = "b3cfa2a32d64652a5b0e809572b204859e334ebb"
        path = root / "results/flat-v2.csv"
        expected, losses = flat.report(path, revision, flat_v2=True)
        self.assertEqual((root / "reports/flat-v2.md").read_text(), expected)
        self.assertEqual(losses, 0)
        with self.assertRaises(ValueError):
            flat.load(path, lists=flat.V2_SNAPPY)
        with tempfile.TemporaryDirectory() as d:
            rows = list(csv.reader(path.read_text().splitlines()))
            self.assertEqual(len(rows), 1 + 256 * 2 * bench.ROUNDS)
            changed = Path(d) / "raw.csv"
            for name, field, value in [
                ("required PLAIN random none", "compressed_data_pages", "1"),
                ("required dict periodic snappy", "compressed_data_pages", "31"),
                ("nullable delta increasing snappy", "compressed_data_pages", "33"),
                ("nullable split random snappy", "command", "flat-write"),
                ("nullable dict random none", "page_rows", "4096"),
                ("required delta random none", "encoding", "plain"),
            ]:
                i = next(i for i, row in enumerate(rows) if row[rows[0].index("case")] == name
                         and row[rows[0].index("command")].endswith("write"))
                row = rows[i].copy()
                row[rows[0].index(field)] = value
                with changed.open("w", newline="") as f:
                    csv.writer(f).writerows([*rows[:i], row, *rows[i+1:]])
                with self.subTest(name=name, field=field), self.assertRaises(ValueError):
                    flat.load(changed, flat_v2=True)
