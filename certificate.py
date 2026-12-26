"""Task 3: Payment Run with Exact Decimals — simplified certificate exercise."""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from dvpay.money import ZERO, fmt, round_paise

RATE = Decimal("24.50")


def calculate_payment(kg: Decimal) -> Decimal:
    return round_paise(kg * RATE)


def build_list(source: Path, destination: Path) -> Decimal:
    by_grower = defaultdict(lambda: ZERO)
    with source.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            by_grower[row["grower_code"]] += Decimal(row["kg"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    total = ZERO
    with destination.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("grower_code", "kilograms", "payment"))
        for grower_code, kg in sorted(by_grower.items()):
            payment = calculate_payment(kg)
            total += payment
            writer.writerow((grower_code, fmt(kg), fmt(payment)))
    print(f"Total of the list: INR {fmt(total)}")
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/collections_2026-11-C2.csv"))
    parser.add_argument("--out", type=Path, default=Path("certificate/payments.csv"))
    args = parser.parse_args()
    build_list(args.data, args.out)
