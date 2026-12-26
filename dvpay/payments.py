"""Decide how each grower is paid (PAYMENT-RULES.md section 7) and clean names for the bank."""
from __future__ import annotations

import re
from typing import Optional

from .bill import GrowerBill
from .loaders import Grower


def clean_account(account_no: str) -> str:
    """Remove spaces and hyphens. Do not validate here."""
    return account_no.replace(" ", "").replace("-", "")


def clean_ifsc(ifsc: str) -> str:
    """Strip spaces and change to upper case. Do not validate here."""
    return ifsc.strip().upper()


def route_payment(bill: GrowerBill, grower: Grower) -> Optional[tuple[str, str]]:
    """Set bill.payment_mode (and bill.account_last4 for bank payments).

    Return an exception row as (reason, detail) for nothing_to_pay or
    invalid_bank_details, or None. (below_standard_leaf is written elsewhere.)
    """
    bill.account_last4 = ""
    if bill.paid == 0:
        bill.payment_mode = "none"
        return "nothing_to_pay", ""
    if grower.payment_mode == "bank":
        account, ifsc = clean_account(grower.account_no), clean_ifsc(grower.ifsc)
        invalid = []
        if not re.fullmatch(r"[0-9]{9,16}", account):
            invalid.append("account_no")
        if not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", ifsc):
            invalid.append("ifsc")
        if invalid:
            bill.payment_mode = "cash"
            return "invalid_bank_details", ";".join(invalid)
        bill.payment_mode = "bank"
        bill.account_last4 = account[-4:]
        return None
    bill.payment_mode = "cash"
    return None


def bank_name(display_name: str, grower_code: str) -> str:
    """Beneficiary name for the bank file: exactly 30 characters (BANK-FILE-FORMAT.md)."""
    name = " ".join(re.sub(r"[^A-Z0-9 ]", " ", display_name.upper()).split())
    return (name or f"MEMBER {grower_code}")[:30].ljust(30)
