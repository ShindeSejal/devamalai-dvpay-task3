"""Compare approved statement layouts without changing either payment run."""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from .money import ZERO, fmt


@dataclass(frozen=True)
class StatementLine:
    text: str
    amount: Decimal | None = None


def read_statement(path: Path) -> dict[str, StatementLine]:
    """Index each statement line by its stable label (including loan ID)."""
    result = {}
    for text in path.read_text(encoding="utf-8").splitlines():
        if not text or text.startswith("-") or text.startswith("Leaf        "):
            continue
        if text.startswith(("Clonal ", "Seedling ")):
            key = text[:12].strip()
            result[key] = StatementLine(text, Decimal(text[42:60].strip()))
        elif re.fullmatch(r"-?\d+\.\d{2}", text[44:60].strip()) and len(text) >= 60:
            key = text[:44].strip()
            result[key] = StatementLine(text, Decimal(text[44:60].strip()))
        elif text.startswith("Below-standard kg"):
            result["Below-standard kg"] = StatementLine(text)
        elif text.startswith("Shifts supplied:"):
            result["Shifts supplied"] = StatementLine(text)
        elif text.startswith("Payment statement"):
            result["Cycle"] = StatementLine(text)
        elif text.startswith("Grower :"):
            result["Grower"] = StatementLine(text)
        elif text.startswith("Centre :"):
            result["Centre"] = StatementLine(text)
        elif text.startswith("Payment:"):
            result["Payment"] = StatementLine(text)
        else:
            result[text] = StatementLine(text)
    return result


def compare_runs(before: Path, after: Path) -> str:
    """Report exact per-line changes and paid deltas, including added/removed statements."""
    def statements(folder):
        directory = folder / "statements"
        if not directory.is_dir():
            raise ValueError(f"missing statements folder: {directory}")
        return {p.stem: read_statement(p) for p in sorted(directory.glob("*.txt"))}

    old, new = statements(before), statements(after)
    changed = []
    for code in sorted(old.keys() | new.keys()):
        left, right = old.get(code, {}), new.get(code, {})
        if left == right and code in old and code in new:
            continue
        old_paid = left.get("AMOUNT PAID", StatementLine("", ZERO)).amount
        new_paid = right.get("AMOUNT PAID", StatementLine("", ZERO)).amount
        if old_paid is None or new_paid is None:
            raise ValueError(f"invalid amount paid line for {code}")
        status = " (added)" if code not in old else " (removed)" if code not in new else ""
        lines = [f"{code}{status}: paid {fmt(old_paid)} -> {fmt(new_paid)} ({new_paid - old_paid:+.2f})"]
        for key in dict.fromkeys((*left, *right)):
            a, b = left.get(key), right.get(key)
            if a == b:
                continue
            previous, current = a.text.strip() if a else "(absent)", b.text.strip() if b else "(absent)"
            # Full statement lines retain quality averages and unrecovered-due annotations.
            # For monetary lines, report the signed change in the displayed amount.
            delta = ""
            if (a and a.amount is not None) or (b and b.amount is not None):
                old_amount = a.amount if a and a.amount is not None else ZERO
                new_amount = b.amount if b and b.amount is not None else ZERO
                delta = f" [amount delta {new_amount - old_amount:+.2f}]"
            lines.extend([f"  {key}{delta}", f"    old: {previous}", f"    new: {current}"])
        changed.append("\n".join(lines))
    if not changed:
        return "No growers changed.\n"
    return f"{len(changed)} grower(s) changed.\n" + "\n".join(changed) + "\n"
