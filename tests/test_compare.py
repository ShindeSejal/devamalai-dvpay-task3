"""Comparison uses stable statement labels, not line positions."""
import tempfile
import unittest
from pathlib import Path

from dvpay.compare import compare_runs


def statement(paid, deduction=None):
    row = lambda label, amount: f"{label:<44}{amount:>16}"
    lines = [row("GROSS", "100.00")]
    if deduction is not None:
        lines.append(row("Less: loan L001", deduction))
    lines.extend([row("NET", paid), row("AMOUNT PAID", paid)])
    return "\n".join(lines) + "\n"


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.a = Path(self.temp.name) / "a"
        self.b = Path(self.temp.name) / "b"
        for folder in (self.a, self.b):
            (folder / "statements").mkdir(parents=True)

    def write(self, folder, code, text):
        (folder / "statements" / f"{code}.txt").write_text(text, encoding="utf-8")

    def test_identical(self):
        for folder in (self.a, self.b):
            self.write(folder, "G0001", statement("100.00"))
        self.assertEqual(compare_runs(self.a, self.b), "No growers changed.\n")

    def test_one_grower_changed_and_amount_delta(self):
        for folder in (self.a, self.b):
            self.write(folder, "G0002", statement("100.00"))
        self.write(self.a, "G0001", statement("100.00"))
        self.write(self.b, "G0001", statement("80.00", "20.00"))
        result = compare_runs(self.a, self.b)
        self.assertIn("1 grower(s) changed.", result)
        self.assertIn("G0001: paid 100.00 -> 80.00 (-20.00)", result)
        self.assertIn("Less: loan L001 [amount delta +20.00]", result)
        self.assertNotIn("G0002", result)

    def test_added_and_removed(self):
        self.write(self.a, "G0001", statement("50.00"))
        self.write(self.b, "G0002", statement("40.00"))
        result = compare_runs(self.a, self.b)
        self.assertIn("G0001 (removed): paid 50.00 -> 0.00 (-50.00)", result)
        self.assertIn("G0002 (added): paid 0.00 -> 40.00 (+40.00)", result)

    def test_due_changes_even_when_paid_is_same(self):
        self.write(self.a, "G0001", statement("80.00", "20.00"))
        self.write(self.b, "G0001", statement("80.00", "20.00").replace("20.00\n", "20.00  (due 25.00)\n"))
        result = compare_runs(self.a, self.b)
        self.assertIn("G0001: paid 80.00 -> 80.00 (+0.00)", result)
        self.assertIn("(due 25.00)", result)

    def test_missing_folder(self):
        with self.assertRaisesRegex(ValueError, "missing statements folder"):
            compare_runs(self.a, self.b / "missing")
