"""Additional edge cases, including end-to-end reconciliation."""
import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from datetime import date
from decimal import Decimal as D
from pathlib import Path

from dvpay.bankfile import build_bank_file
from dvpay.bill import compute_bill
from dvpay.cli import main
from dvpay.cycle import bonus_threshold, parse_cycle_id
from dvpay.money import to_money
from dvpay.payments import route_payment
from dvpay.rates import load_charts
from helpers import DATA, GOLDEN, bag, grower, loan, sale

CYCLE = parse_cycle_id("2026-11-C2")


class MyCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.charts = load_charts(DATA)

    def bill(self, bags=(), loans=(), sales=(), cf="0.00", g=None):
        return compute_bill(g or grower(), CYCLE, list(bags), list(loans),
                            list(sales), D(cf), self.charts)

    def test_two_loans_are_sorted_and_capped(self):
        b = self.bill([bag(11)], [loan("L002", "50.00", "100.00"), loan("L001", "60.00", "20.00")])
        self.assertEqual([(d.ref, d.recovered) for d in b.deductions],
                         [("L001", D("20.00")), ("L002", D("50.00"))])
        self.assertEqual(b.loan_balances, [("L001", D("0.00")), ("L002", D("50.00"))])

    def test_input_sales_without_leaf(self):
        b = self.bill(sales=[sale(16, "45.25"), sale(21, "10.00")])
        self.assertEqual((b.gross, b.paid, b.carry_forward_closing), (D("0.00"), D("0.00"), D("45.25")))
        self.assertEqual(route_payment(b, grower()), ("nothing_to_pay", ""))

    def test_closed_loan_does_not_add_deduction(self):
        b = self.bill([bag(11)], [loan("L001", "60.00", "0.00")])
        self.assertEqual(b.deductions, [])
        self.assertEqual(b.loan_balances, [])

    def test_february_leap_cycle(self):
        c = parse_cycle_id("2028-02-C3")
        self.assertEqual((c.end, c.shifts, bonus_threshold(c.shifts)), (date(2028, 2, 29), 18, 15))

    def test_no_bank_payments(self):
        self.assertEqual(build_bank_file([], {}, CYCLE, CYCLE.default_pay_date),
                         "H20261123" + "0004012000172635" + "DVPAY202611C2".ljust(16) + " " * 39 + "\r\n"
                         + "T" + "0" * 20 + " " * 59 + "\r\n")

    def test_to_money_is_half_up(self):
        self.assertEqual(to_money("2.675"), D("2.68"))

    def test_invalid_cycle_no_traceback(self):
        output = io.StringIO()
        with redirect_stderr(output):
            status = main(["run", "--cycle", "2026-11-C9"])
        self.assertEqual(status, 1)
        self.assertIn("not a cycle id", output.getvalue())

    def test_pay_date_and_full_output_reconciles(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["run", "--data", str(DATA), "--cycle", CYCLE.id,
                                       "--out", str(root), "--pay-date", "2026-11-25"]), 0)
            out = root / CYCLE.id
            summary = json.loads((out / "summary.json").read_text())
            self.assertEqual(summary["pay_date"], "2026-11-25")
            raw = (out / f"bank_credit_{CYCLE.id}.txt").read_bytes()
            lines = raw.split(b"\r\n")
            self.assertEqual(lines.pop(), b"")
            self.assertTrue(all(len(line) == 80 and line.isascii() for line in lines))
            self.assertTrue(lines[0].startswith(b"H20261125"))
            details = lines[1:-1]
            self.assertEqual(int(lines[-1][1:6]), len(details))
            self.assertEqual(int(lines[-1][6:21]), sum(int(line[33:45]) for line in details))
            self.assertEqual(D(summary["bank"]["total"]) * 100, int(lines[-1][6:21]))
            with (out / "cash_register.csv").open(newline="", encoding="utf-8") as f:
                cash = list(csv.DictReader(f))
            self.assertEqual(sum((D(r["amount"]) for r in cash), D("0.00")), D(summary["cash"]["total"]))
            self.assertEqual(D(summary["bank"]["total"]) + D(summary["cash"]["total"]), D(summary["paid"]))
            self.assertEqual(D(summary["gross"]) - sum(map(D, summary["recovered"].values())), D(summary["net"]))
            self.assertEqual(summary["statements"], len(list((out / "statements").glob("*.txt"))))
            for golden in GOLDEN.glob("*.txt"):
                self.assertEqual((out / "statements" / golden.name).read_text(), golden.read_text())
            with (out / "loans_closing.csv").open(newline="", encoding="utf-8") as f:
                for loan_row in csv.DictReader(f):
                    self.assertEqual(D(loan_row["balance_before"]) - D(loan_row["recovered"]),
                                     D(loan_row["balance_after"]))


if __name__ == "__main__":
    unittest.main()
