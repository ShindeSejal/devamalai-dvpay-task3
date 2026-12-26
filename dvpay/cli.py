"""Command line:  python -m dvpay run --data data --cycle 2026-11-C2 --out out [--pay-date 2026-11-23]"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
import sys
from datetime import date
from pathlib import Path

from .cycle import parse_cycle_id
from .loaders import load_collections, load_input_sales, load_loans, load_growers, load_opening_carry_forward
from .rates import load_charts
from .bill import DEDUCTION_ORDER, compute_bill
from .money import ZERO, fmt
from .payments import route_payment
from .bankfile import build_bank_file
from .statement import render_statement
from .compare import compare_runs


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="dvpay", description="Devamalai ten-day payment run (fictional co-operative).")
    sub = p.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="compute bills and write all output files for one cycle")
    run.add_argument("--data", type=Path, default=Path("data"), help="folder with the input CSV files")
    run.add_argument("--cycle", required=True, help="cycle id, for example 2026-11-C2")
    run.add_argument("--out", type=Path, default=Path("out"), help="output root; files go to OUT/<cycle-id>/")
    run.add_argument("--pay-date", type=date.fromisoformat, default=None,
                     help="payment date YYYY-MM-DD (default: 3 days after the cycle ends)")
    compare = sub.add_parser("compare", help="compare two payment output folders")
    compare.add_argument("before", type=Path, help="original cycle output folder")
    compare.add_argument("after", type=Path, help="changed cycle output folder")
    return p


def run_cycle(data_dir: Path, cycle_id: str, out_root: Path, pay_date: date | None) -> int:
    """Do the whole payment run and write every file listed in PAYMENT-RULES.md section 9.

    Collections file name: data/collections_<cycle-id>.csv
    Return 0 on success. On a bad cycle id or a missing input file, print one clear
    line to stderr and return 1 (no traceback).
    """
    try:
        cycle = parse_cycle_id(cycle_id)
        growers = load_growers(data_dir / "growers.csv")
        collections = load_collections(data_dir / f"collections_{cycle_id}.csv")
        loans = load_loans(data_dir / "loan_ledger.csv")
        sales = load_input_sales(data_dir / "input_sales.csv")
        carry = load_opening_carry_forward(data_dir / "opening_carry_forward.csv")
        charts = load_charts(data_dir)
    except (ValueError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    pay_date = pay_date or cycle.default_pay_date
    collections_by = defaultdict(list)
    loans_by = defaultdict(list)
    sales_by = defaultdict(list)
    for row in collections:
        if cycle.contains(row.date):
            collections_by[row.grower_code].append(row)
    for row in loans:
        loans_by[row.grower_code].append(row)
    for row in sales:
        if cycle.contains(row.date):
            sales_by[row.grower_code].append(row)
    eligible = (set(collections_by) | set(sales_by)
                | {loan.grower_code for loan in loans if loan.balance_before > ZERO}
                | {code for code, amount in carry.items() if amount > ZERO})
    missing = eligible - growers.keys()
    if missing:
        print(f"Error: unknown grower(s): {', '.join(sorted(missing))}", file=sys.stderr)
        return 1
    bills = []
    exceptions = []
    for code in sorted(eligible):
        grower = growers[code]
        bill = compute_bill(grower, cycle, collections_by[code], loans_by[code],
                            sales_by[code], carry.get(code, ZERO), charts)
        exception = route_payment(bill, grower)
        if exception:
            exceptions.append((code, *exception))
        if bill.below_standard_kg > ZERO:
            exceptions.append((code, "below_standard_leaf", fmt(bill.below_standard_kg)))
        bills.append(bill)

    output = out_root / cycle.id
    statements = output / "statements"
    bank_file = build_bank_file(bills, growers, cycle, pay_date)
    statements.mkdir(parents=True, exist_ok=True)
    # Remove only obsolete generated statements on a repeat run.
    expected = {f"{b.grower_code}.txt" for b in bills}
    for old in statements.glob("G*.txt"):
        if old.name not in expected:
            old.unlink()
    for bill in bills:
        (statements / f"{bill.grower_code}.txt").write_bytes(render_statement(bill, cycle).encode("utf-8"))
    (output / f"bank_credit_{cycle.id}.txt").write_bytes(bank_file.encode("ascii"))

    def write_register(name, header, rows):
        with (output / name).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)

    bank_bills = [b for b in bills if b.payment_mode == "bank"]
    cash_bills = sorted((b for b in bills if b.payment_mode == "cash"),
                        key=lambda b: (b.centre_id, b.grower_code))
    write_register("cash_register.csv", ("centre_id", "grower_code", "display_name", "amount"),
                   ((b.centre_id, b.grower_code, b.display_name, fmt(b.paid)) for b in cash_bills))
    write_register("carry_forward_closing.csv", ("grower_code", "amount"),
                   ((b.grower_code, fmt(b.carry_forward_closing)) for b in bills if b.carry_forward_closing > ZERO))
    balances = {loan_id: balance for bill in bills for loan_id, balance in bill.loan_balances}
    write_register("loans_closing.csv", ("loan_id", "grower_code", "balance_before", "recovered", "balance_after"),
                   ((loan.loan_id, loan.grower_code, fmt(loan.balance_before),
                     fmt(loan.balance_before - balances.get(loan.loan_id, loan.balance_before)),
                     fmt(balances.get(loan.loan_id, loan.balance_before)))
                    for loan in sorted(loans, key=lambda loan: loan.loan_id)))
    write_register("exceptions.csv", ("grower_code", "reason", "detail"), sorted(exceptions))

    def total(field, population=bills):
        return fmt(sum((getattr(b, field) for b in population), ZERO))

    summary = {
        "cycle": cycle.id,
        "pay_date": pay_date.isoformat(),
        "statements": len(bills),
        "leaf_kg": fmt(sum((b.clonal.kg + b.seedling.kg for b in bills), ZERO)),
        "leaf_value": total("leaf_value"),
        "bonus": total("bonus"),
        "gross": total("gross"),
        "recovered": {kind: fmt(sum((d.recovered for b in bills for d in b.deductions if d.kind == kind), ZERO))
                      for kind in DEDUCTION_ORDER},
        "net": total("net"),
        "paid": total("paid"),
        "bank": {"count": len(bank_bills), "total": total("paid", bank_bills)},
        "cash": {"count": len(cash_bills), "total": total("paid", cash_bills)},
        "nothing_to_pay": sum(b.payment_mode == "none" for b in bills),
        "carry_forward_closing": total("carry_forward_closing"),
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"{cycle.id}: {len(bills)} statements; total paid INR {summary['paid']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "run":
        return run_cycle(args.data, args.cycle, args.out, args.pay_date)
    if args.command == "compare":
        try:
            print(compare_runs(args.before, args.after), end="")
        except (ValueError, OSError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
