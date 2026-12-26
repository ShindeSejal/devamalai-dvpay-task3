"""Create a reproducible changed copy of the synthetic input, never edit original data."""
from __future__ import annotations

import argparse
import csv
import shutil
from pathlib import Path


def edit_csv(path, edit):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream))
    edit(rows)
    with path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows(rows)


def make_changed_input(source, destination):
    shutil.copytree(source, destination)  # refuses to overwrite an existing directory

    def rate(rows):
        column = rows[0].index("0.0")
        row = next(r for r in rows[1:] if r[0] == "50")
        assert row[column] == "22.00"
        row[column] = "23.00"  # one bag of grower G0732 in this cycle

    def loan(rows):
        row = next(r for r in rows[1:] if r[0] == "L0201")
        assert row[3] == "1450.00"
        row[3] = "1350.00"  # G0613

    def cancel(rows):
        # The input is already-clean bag data and has no cancellation flag.
        # Remove precisely the accepted delivery that is now cancelled (G0050).
        target = ["2026-11-11", "M", "C01", "G0050", "clonal", "24.06", "66.9", "2.1"]
        assert rows.count(target) == 1
        rows.remove(target)

    edit_csv(destination / "rate_chart_clonal.csv", rate)
    edit_csv(destination / "loan_ledger.csv", loan)
    edit_csv(destination / "collections_2026-11-C2.csv", cancel)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    make_changed_input(args.source, args.destination)
