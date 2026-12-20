import unittest

from conformance.requirements import audit, markers


class RequirementAudit(unittest.TestCase):
    def setUp(self):
        self.sources = {"A": ["MUST **not** fail. It should", "* not panic."]}
        self.tested = dict(at=1, level="MUST NOT", role="both", rule="Round-trip empty values",
                           status="tested", read=["r"], write=["w"], negative=["n"])
        self.other = dict(at=1, nth=2, level="SHOULD NOT", role="context", rule="Example",
                          status="context", note="Example only")
        self.entries = {"A-001": self.tested, "A-002": self.other}
        self.ledger = {"chapter": {"A": self.entries}, "revision": "pin"}

    def check(self):
        audit(self.sources, "pin", self.ledger, dict(r="reader", w="writer", n="negative"))

    def test_rule_markers(self):
        self.assertEqual(markers(["*must* not, SHALL NOT", "shoulder mustache", "shall"]),
                         {(1, 1): "MUST NOT", (1, 2): "SHALL NOT", (3, 1): "SHALL"})
        self.check()
        self.entries["A-003"] = dict(self.other, level="OTHER", at=2)
        del self.entries["A-003"]["nth"]
        self.check()

    def test_rule_source_drift(self):
        self.sources["A"].append("Must work.")
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            self.check()
        self.sources["A"].pop()
        self.sources["B"] = ["A new chapter"]
        with self.assertRaisesRegex(ValueError, "chapters"):
            self.check()
        self.sources.pop("B")
        self.ledger["revision"] = "changed"
        with self.assertRaisesRegex(ValueError, "revision"):
            self.check()

    def test_rule_duplicate_ids_and_markers(self):
        self.entries["A-003"] = self.other
        with self.assertRaisesRegex(ValueError, "duplicate source"):
            self.check()
        del self.entries["A-003"]
        self.sources["B"] = ["MUST NOT"]
        self.ledger["chapter"]["B"] = {"A-001": self.tested}
        with self.assertRaisesRegex(ValueError, "duplicate requirement"):
            self.check()

    def test_rule_evidence_guardrails(self):
        for change in (dict(at=0), dict(at=True), dict(nth=0), dict(level="MUST"), dict(rule=" "),
                       dict(read=[]), dict(read=["r", "r"]), dict(negative=["skipped"]),
                       dict(role="read"), dict(status="open"), dict(status="partial"),
                       dict(status="unknown"), dict(wirte=["w"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.entries["A-001"] = dict(self.tested, **change)
                self.check()
        self.entries["A-001"] = self.tested
        del self.tested["write"]
        with self.assertRaisesRegex(ValueError, "each direction"):
            self.check()
        self.tested.update(status="partial", note="Reader only")
        self.check()
        del self.other["note"]
        with self.assertRaisesRegex(ValueError, "scope or reason"):
            self.check()

    def test_pinned_rule_inventory(self):
        import tomllib
        from conformance.requirements import LEDGER, chapters

        sources = chapters(LEDGER.parents[1] / ".cache/parquet-format")
        self.assertEqual(len(sources), 13)
        self.assertEqual(sum(len(markers(lines)) for lines in sources.values()), 303)
        groups = tomllib.loads(LEDGER.read_text())["chapter"]
        self.assertEqual(sum(item["level"] == "OTHER" for group in groups.values()
                             for item in group.values()), 21)
        self.assertEqual(groups["LogicalTypes.md"]["LOG-110"]["at"], 1048)
