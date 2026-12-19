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
