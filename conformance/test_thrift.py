"""Keep catalog coverage auditable when the pinned Thrift revision changes."""
from collections import Counter
from pathlib import Path
import unittest

from conformance.thrift import inventory


class Inventory(unittest.TestCase):
    def test_pinned_inventory(self):
        spec = Path(__file__).resolve().parents[1] / ".cache/parquet-format/src/main/thrift/parquet.thrift"
        groups = inventory(spec.read_text())
        self.assertEqual(len(groups), 69)
        self.assertEqual(Counter(kind for kind, members in groups.values() for _ in members),
                         {"enum": 63, "union": 31, "struct": 145})
        self.assertEqual(groups["IndexPageHeader"], ("struct", []))
        self.assertIn("is_compressed", groups["DataPageHeaderV2"][1])
        self.assertIn("AES_GCM_CTR_V1", groups["EncryptionAlgorithm"][1])

    def test_inventory_errors(self):
        for text in ("service Unparsed {}", "struct Bad { unparsed }",
                     "enum D { A = 0;\n B = 0; }",
                     "union D { 1: A item\n2: B item }",
                     "struct X {} struct X {}"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                inventory(text)

    def test_shared_evidence(self):
        from conformance.thrift import expand_evidence
        block = {"members": ["A.one", "A.two"], "read": "test_reader"}
        for bad in (block, {"members": []}, {"members": ["A.one"], "typo": "test_x"},
                    {"members": ["A.two"], "write": ""}):
            with self.assertRaises(ValueError):
                expand_evidence(dict(evidence=[block, bad], metadata=[], read={}, write={}))
        other = {"members": ["A.one"], "write": "test_writer"}
        catalog = expand_evidence(dict(evidence=[block, other], metadata=[], read={}, write={}))
        self.assertEqual(catalog["metadata"], ["A.one", "A.two"])
        self.assertEqual(catalog["read"], {"A.one": "test_reader", "A.two": "test_reader"})
        self.assertEqual(catalog["write"], {"A.one": "test_writer"})

    def test_all_members_have_evidence(self):
        import tomllib
        from conformance.thrift import expand_evidence
        root = Path(__file__).resolve().parents[1]
        spec = root / ".cache/parquet-format/src/main/thrift/parquet.thrift"
        catalog = expand_evidence(tomllib.loads((root / "conformance/features.toml").read_text()))
        members = {f"{name}.{key}" for name, (_, fields) in inventory(spec.read_text()).items()
                   for key in fields}
        # report.py also checks that each named test actually passed.
        for direction in ("read", "write"):
            self.assertEqual(set(catalog[direction]), members)
            self.assertTrue(all(catalog[direction].values()))
