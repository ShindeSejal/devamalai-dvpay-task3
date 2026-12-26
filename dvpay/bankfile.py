"""Build the NSB-BULK v1 upload file (see BANK-FILE-FORMAT.md)."""
from __future__ import annotations

from datetime import date

from .bill import GrowerBill
from .cycle import Cycle
from .loaders import Grower
from .money import to_paise
from .payments import bank_name, clean_account, clean_ifsc

DEBIT_ACCOUNT = "0004012000172635"


def build_bank_file(bills: list[GrowerBill], growers: dict[str, Grower], cycle: Cycle, pay_date: date) -> str:
    """Return the whole file as one string with CRLF line endings.

    Include only bills whose payment_mode is "bank", sorted by centre_id, then grower_code.
    """
    def number(value: int, width: int) -> str:
        if not 0 <= value < 10 ** width:
            raise ValueError(f"bank field overflow: {value} exceeds {width} digits")
        return f"{value:0{width}d}"

    bank_bills = sorted((b for b in bills if b.payment_mode == "bank"),
                        key=lambda b: (b.centre_id, b.grower_code))
    batch = ("DVPAY" + cycle.id.replace("-", "")).ljust(16)
    lines = [f"H{pay_date:%Y%m%d}{DEBIT_ACCOUNT}{batch}" + " " * 39]
    total = 0
    for seq, bill in enumerate(bank_bills, 1):
        grower = growers[bill.grower_code]
        amount = to_paise(bill.paid)
        total += amount
        lines.append("D" + number(seq, 5) + clean_account(grower.account_no).zfill(16)
                     + clean_ifsc(grower.ifsc) + number(amount, 12)
                     + bank_name(grower.display_name, grower.grower_code) + bill.grower_code)
    lines.append("T" + number(len(bank_bills), 5) + number(total, 15) + " " * 59)
    if any(len(line) != 80 or not line.isascii() or "\r" in line or "\n" in line for line in lines):
        raise ValueError("bank file contains a non-ASCII or non-80-character line")
    return "\r\n".join(lines) + "\r\n"
