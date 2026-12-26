"""One grower's bill for one cycle. The data classes are final; the functions are yours."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from .cycle import Cycle, bonus_threshold
from .loaders import Collection, InputSale, Loan, Grower
from .money import ZERO, round_paise, round_rupee
from .rates import RateChart

DEDUCTION_ORDER = ("carry_forward", "share_capital", "loan", "inputs")


@dataclass
class LeafLine:
    leaf: str                    # "clonal" or "seedling"
    kg: Decimal = ZERO
    avg_flc: Optional[Decimal] = None        # kg-weighted average, 2 decimals, None if no kg
    avg_moisture: Optional[Decimal] = None   # kg-weighted average, 2 decimals, None if no kg
    amount: Decimal = ZERO


@dataclass
class DeductionLine:
    kind: str                      # one of DEDUCTION_ORDER
    ref: str                       # loan_id for "loan" lines, "" for the others
    due: Decimal
    recovered: Decimal = ZERO


@dataclass
class GrowerBill:
    grower_code: str
    display_name: str
    centre_id: str
    clonal: LeafLine
    seedling: LeafLine
    below_standard_kg: Decimal
    shifts_supplied: int
    cycle_shifts: int
    bonus_threshold: int
    leaf_value: Decimal
    bonus: Decimal
    gross: Decimal
    deductions: list[DeductionLine]          # only lines with due > 0, in DEDUCTION_ORDER
    net: Decimal
    rounding: Decimal
    paid: Decimal
    carry_forward_closing: Decimal
    loan_balances: list[tuple[str, Decimal]] = field(default_factory=list)  # (loan_id, balance_after)
    payment_mode: str = ""                   # set by payments.route_payment(): "bank", "cash" or "none"
    account_last4: str = ""                  # set by payments.route_payment() for bank payments


def recover(gross: Decimal, deductions: list[DeductionLine]) -> list[DeductionLine]:
    """Fill in .recovered for each line, in order, never taking more than is left of gross.

    PAYMENT-RULES.md section 5. Return the same list.
    """
    remaining = gross
    for line in deductions:
        line.recovered = min(line.due, remaining)
        remaining -= line.recovered
    return deductions


def compute_bill(
    grower: Grower,
    cycle: Cycle,
    collections: list[Collection],
    loans: list[Loan],
    input_sales: list[InputSale],
    opening_carry_forward: Decimal,
    charts: dict[str, RateChart],
) -> GrowerBill:
    """Build the bill for one grower.

    collections, loans and input_sales hold ALL rows for this grower (any date).
    Filter by cycle yourself. Leave payment_mode and account_last4 empty here.

    Notes:
      - loan_balances lists every loan of this grower whose balance_before > 0,
        sorted by loan_id.
      - avg_flc / avg_moisture = sum(kg * value) / sum(kg), rounded to paise.
    """
    rows = [r for r in collections if cycle.contains(r.date)]
    shifts = {(r.date, r.shift) for r in rows}
    threshold = bonus_threshold(cycle.shifts)
    below_standard_kg = ZERO
    leaf_lines = {}
    for leaf in ("clonal", "seedling"):
        line = LeafLine(leaf)
        weighted_flc = weighted_moisture = ZERO
        for row in rows:
            if row.leaf != leaf:
                continue
            rate, below = charts[leaf].rate_for(row.flc, row.moisture)
            line.kg += row.kg
            line.amount += round_paise(row.kg * rate)
            weighted_flc += row.kg * row.flc
            weighted_moisture += row.kg * row.moisture
            if below:
                below_standard_kg += row.kg
        if line.kg:
            line.avg_flc = round_paise(weighted_flc / line.kg)
            line.avg_moisture = round_paise(weighted_moisture / line.kg)
        leaf_lines[leaf] = line

    clonal, seedling = leaf_lines["clonal"], leaf_lines["seedling"]
    leaf_value = clonal.amount + seedling.amount
    bonus = (round_paise((clonal.kg + seedling.kg) * Decimal("0.50"))
             if len(shifts) >= threshold else ZERO)
    gross = leaf_value + bonus
    deductions = []

    def add_due(kind, ref, amount):
        if amount > ZERO:
            deductions.append(DeductionLine(kind, ref, amount))

    add_due("carry_forward", "", opening_carry_forward)
    if (cycle.end - grower.joined_on).days < 365:
        add_due("share_capital", "", min(Decimal("150.00"), round_paise(leaf_value * Decimal("0.02"))))
    active_loans = sorted((loan for loan in loans if loan.balance_before > ZERO), key=lambda loan: loan.loan_id)
    for loan in active_loans:
        add_due("loan", loan.loan_id, min(loan.instalment, loan.balance_before))
    add_due("inputs", "", sum((sale.amount for sale in input_sales if cycle.contains(sale.date)), ZERO))
    recover(gross, deductions)
    net = gross - sum((line.recovered for line in deductions), ZERO)
    paid = round_rupee(net)
    closing = sum((line.due - line.recovered for line in deductions if line.kind != "loan"), ZERO)
    recovered_loans = {line.ref: line.recovered for line in deductions if line.kind == "loan"}
    balances = [(loan.loan_id, loan.balance_before - recovered_loans.get(loan.loan_id, ZERO))
                for loan in active_loans]
    return GrowerBill(
        grower.grower_code, grower.display_name, grower.centre_id,
        clonal, seedling, below_standard_kg, len(shifts), cycle.shifts, threshold,
        leaf_value, bonus, gross, deductions, net, paid - net, paid, closing, balances,
    )
