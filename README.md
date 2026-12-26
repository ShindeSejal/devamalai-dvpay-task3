# Task 3: Payment Run with Exact Decimals

A complete implementation of the fictional Devamalai Small Tea Growers' Co-operative's ten-day payment run for **2026-11-C2** (11–20 November 2026).

**Synthetic data only.** The names, account numbers, bank and IFSC-style codes are fictional. The bank upload is a programming exercise; never transmit it to a real bank or use it for a real payment.

## Quick start

Python 3.9+; standard library only. Run all commands from this repository's root.

```bash
python -m unittest discover -s tests -v
python -m dvpay run --data data --cycle 2026-11-C2 --out out
python -m dvpay run --data data --cycle 2026-11-C2 --out out_custom --pay-date 2026-11-25
```

The default run prints:
```text
2026-11-C2: 157 statements; total paid INR 1377019.00
```

The default payment date is 23 November 2026. An invalid cycle returns exit code 1 (no traceback):

```text
$ python -m dvpay run --cycle 2026-11-C9
Error: not a cycle id: '2026-11-C9' (expected e.g. 2026-11-C2)
```

## Certificate exercise (simplified)

The optional full project below follows the approved rate charts and deductions. The separate certificate exercise follows START-HERE.md literally, using a single INR 24.50 rate and **all rows in the supplied deliveries file**, rather than the cycle-filtered accounting rules.

```bash
python -c "print(0.1 + 0.2)"
python certificate.py
python -m unittest discover -s tests -p test_certificate.py -v
```

The first command prints `0.30000000000000004`, showing the risk of binary floating-point arithmetic. The second reads the CSV and groups kilograms by grower code. It parses each kg value directly as Decimal from the input string. The grouped weight is multiplied by Decimal("24.50"), then rounded to two places using ROUND_HALF_UP. The CSV records grower code, kilograms and payment, and the program sums those rounded payments with Decimal. Three tests cover ten kilograms, zero kilograms and half-paise rounding. The total and CSV are generated reproducibly; no floating-point money is used.

```text
Total of the list: INR 1361581.28
```

The list is saved in `certificate/payments.csv`.

## Files and results

- `PAYMENT-RULES.md` and `BANK-FILE-FORMAT.md`: original board specifications.
- `data/`: original, unchanged synthetic input files.
- `dvpay/`: payment package.
- `tests/`: all supplied tests and golden statements, plus original edge-case and comparison tests.
- `out/2026-11-C2/`: 157 individual statements, bank file, four supporting CSV registers and summary.json.
- `examples/`: reproducible changed-input example and compare output.
- `docs/`: initial test failure log, implementation-stage test summaries, final test output.
- `certificate.py`: independent simplified certificate exercise.

| Run metric | Value |
|---|---:|
| Leaf kg | 55,284.05 |
| Leaf value | INR 1,566,053.04 |
| Regular supplier bonus | INR 23,403.52 |
| Gross | INR 1,589,456.56 |
| Recovered carry-forward | INR 7,790.00 |
| Recovered share capital | INR 1,825.94 |
| Recovered loans | INR 19,936.56 |
| Recovered input credit | INR 182,878.58 |
| Net before whole-rupee rounding | INR 1,377,025.48 |
| **Total paid** | **INR 1,377,019.00** |
| Bank payments (134) | INR 1,188,105.00 |
| Cash payments (19) | INR 188,914.00 |
| Nothing to pay | 4 |
| Closing carry-forward | INR 16,086.42 |

## Starter code audit

The first local Git commit contains the supplied starter files unchanged. The original test suite ran 42 tests: 8 passed, 4 failed and 30 errored.

| Module | Original status |
|---|---|
| `__init__.py`, `__main__.py` | Finished metadata and entry point |
| `money.py` | Formatting and paise conversion work; incorrect money parsing/rounding; TODO rupee rounding |
| `cycle.py` | Cycle data class, contains and payment date work; C3 bug; TODO threshold |
| `loaders.py` | Data classes and CSV loaders present; kg erroneously parsed as float |
| `rates.py` | Chart loading works; TODO rate selection |
| `bill.py` | Data classes final; TODO recovery and bill computation |
| `payments.py` | TODO bank cleaning, routing, and beneficiary-name formatting |
| `bankfile.py` | TODO fixed-width writer |
| `cli.py` | Run argument parser present; TODO run orchestration and missing clean error handling |
| `statement.py` | Approved and unchanged |

### Bugs I fixed

| File/function | What was wrong | Why it matters for a grower's money | Fix |
|---|---|---|---|
| money.py / round_paise | Converted Decimal to float and used round() | A tie can round to the wrong paisa on every bag | quantize with ROUND_HALF_UP directly on Decimal |
| money.py / to_money | Implicit context rounding (normally half-even) | A credit or opening balance containing a half-paisa could be rounded down against policy | Use round_paise on Decimal(text) |
| loaders.py / load_collections | kg parsed as float | Binary approximation and mixed Decimal arithmetic make bag values inaccurate or crash billing | Parse kg as Decimal directly from CSV |
| cycle.py / parse_cycle_id | C3 always ended on the 30th | Missed day 31, wrong threshold, and invalid February dates | Use calendar.monthrange for month end |
| cycle.py / parse_cycle_id | Regex match could accept a terminal newline | An invalid cycle ID could select incorrect or missing input paths | Require a full match |
| cli.py / run_cycle | Cycle parsing was not caught; missing-file handling unfinished | A failed payment run should be clearly reported, not confused with a successful run | Catch invalid cycle IDs and missing files before generating outputs |

### Initial failing/erroring test classification

Existing bugs:
- `test_collection_values_are_decimals` — float kg loader.
- `test_c3_in_a_31_day_month`, `test_c3_in_february` — fixed month-end date.
- `test_round_paise_classic_float_trap`, `test_round_paise_half_up` — float and incorrect rounding.

Unfinished functions (TODO):
- `test_round_rupee` — rupee rounding.
- `test_bonus_threshold_rounds_up` — integer threshold.
- `test_above_the_chart_uses_the_top_row`, `test_below_standard_flc`, `test_exact_cells`, `test_flc_rounds_down_and_moisture_rounds_up`, `test_wet_leaf_is_below_standard` — rate selection.
- `test_enough_gross`, `test_short_gross_follows_the_order` — recovery.
- `test_bonus_at_exactly_the_threshold`, `test_clonal_and_seedling_in_one_round_count_once`, `test_rows_outside_the_cycle_are_ignored`, `test_share_capital_365_day_boundary`, `test_share_capital_is_capped`, `test_share_capital_two_percent`, `test_short_gross_loans_and_carry_forward`, `test_simple_bill_without_bonus` — bill computation.
- `test_new_grower_with_bad_ifsc_and_below_standard_leaf`, `test_regular_supplier_paid_by_bank`, `test_short_gross_with_carry_forward` — bill computation and payment routing.
- `test_name_with_no_latin_letters`, `test_punctuation_becomes_spaces`, `test_spaces_collapse_and_long_names_are_cut` — bank beneficiary names.
- `test_both_details_invalid`, `test_cash_grower`, `test_invalid_ifsc_falls_back_to_cash`, `test_nothing_to_pay`, `test_valid_bank_details_after_cleaning` — payment routing.
- `test_layout` — routing and bank-file layout.

Each TODO group was implemented in the prescribed order, running the original 42 tests at each step (see `docs/implementation-stages.txt`). No supplied tests, data classes, golden files or statement layout were edited.

## Decisions

1. Use Decimal from the CSV string and round each bag before summing; rounding only the total would violate the board's per-bag rule.
2. Count unique (date, shift) pairs, use exact integer ceiling for 80%, and compute weighted quality averages by kilograms rather than averaging bag percentages equally.
3. Recover non-loan carry-forward and liabilities in the specified order; never turn a missed loan instalment into a duplicate carry-forward debt. Include closed loans in the loan register, not in statements.
4. Apply the zero-payment rule before validation of bank details, and never silently correct an O to a zero in an IFSC.
5. Encode the fixed-width bank file as ASCII bytes with explicit CRLF, validate length, and protect its line endings in Git. Compare statements by stable labels rather than positional line numbers, preserving changed due annotations and payment mode.

## Comparison command

Compare the cycle output directories (not the parent output roots):

```bash
python examples/changed_input.py data data_changed
python -m dvpay run --data data_changed --cycle 2026-11-C2 --out out_changed
python -m dvpay compare out/2026-11-C2 out_changed/2026-11-C2
python -m dvpay compare out/2026-11-C2 out/2026-11-C2
```

The example copies the source data and refuses to overwrite an existing destination. Changes: clonal chart cell FLC 50, moisture 0.0 from 22.00 to 23.00 (G0732); loan L0201 instalment 1450.00 to 1350.00 (G0613); remove one accepted bag of 24.06 kg for G0050 dated 11 November, morning (the clean input schema has no cancellation status; removal simulates a corrected export). Original data and official outputs are untouched. Exactly three growers change; total paid changes from 1377019.00 to 1376450.00, a reduction of 569.00.

Full comparison output:

```text
3 grower(s) changed.
G0050: paid 9924.00 -> 9246.00 (-678.00)
  Clonal [amount delta -666.46]
    old: Clonal          391.64     70.64      2.13          11678.29
    new: Clonal          367.58     70.88      2.14          11011.83
  Shifts supplied
    old: Shifts supplied: 20 of 20 (bonus needs 16)
    new: Shifts supplied: 19 of 20 (bonus needs 16)
  Leaf value [amount delta -666.46]
    old: Leaf value                                          11678.29
    new: Leaf value                                          11011.83
  Regular supplier bonus [amount delta -12.03]
    old: Regular supplier bonus                                195.82
    new: Regular supplier bonus                                183.79
  GROSS [amount delta -678.49]
    old: GROSS                                               11874.11
    new: GROSS                                               11195.62
  NET [amount delta -678.49]
    old: NET                                                  9924.11
    new: NET                                                  9245.62
  Rounding [amount delta +0.49]
    old: Rounding                                               -0.11
    new: Rounding                                                0.38
  AMOUNT PAID [amount delta -678.00]
    old: AMOUNT PAID                                          9924.00
    new: AMOUNT PAID                                          9246.00
G0613: paid 3784.00 -> 3884.00 (+100.00)
  Less: loan L0201 [amount delta -100.00]
    old: Less: loan L0201                                     1450.00
    new: Less: loan L0201                                     1350.00
  NET [amount delta +100.00]
    old: NET                                                  3784.49
    new: NET                                                  3884.49
  AMOUNT PAID [amount delta +100.00]
    old: AMOUNT PAID                                          3784.00
    new: AMOUNT PAID                                          3884.00
  Loan L0201 balance after this cycle [amount delta +100.00]
    old: Loan L0201 balance after this cycle                 19000.00
    new: Loan L0201 balance after this cycle                 19100.00
G0732: paid 7606.00 -> 7615.00 (+9.00)
  Clonal [amount delta +8.40]
    old: Clonal          364.80     68.29      1.59          10323.85
    new: Clonal          364.80     68.29      1.59          10332.25
  Leaf value [amount delta +8.40]
    old: Leaf value                                          10323.85
    new: Leaf value                                          10332.25
  GROSS [amount delta +8.40]
    old: GROSS                                               10506.25
    new: GROSS                                               10514.65
  NET [amount delta +8.40]
    old: NET                                                  7606.25
    new: NET                                                  7614.65
  Rounding [amount delta +0.60]
    old: Rounding                                               -0.25
    new: Rounding                                                0.35
  AMOUNT PAID [amount delta +9.00]
    old: AMOUNT PAID                                          7606.00
    new: AMOUNT PAID                                          7615.00
```

For identical folders the result is `No growers changed.` A statement added or removed is reported separately. Compare flags text changes as well as monetary changes, even if the net paid is unchanged.

## Reviewer check questions

- `round(2.675, 2)` returns 2.67 because 2.675 is represented by a binary float slightly below the mathematical tie. Python's round also uses ties-to-even on exact ties. With literal Decimal("2.675") and ROUND_HALF_UP, the payment is 2.68. Small errors repeated over thousands of bags can affect a co-operative's accounts.
- A clonal bag at FLC 71.9 and moisture 2.1 uses row 71, column 2.5: INR 29.95/kg. Moisture 6.1 exceeds the chart limit, so it gets INR 12.00/kg.
- A collection on 21 November is excluded from C2 (11–20 November inclusive).
- Recover carry-forward, share capital, loans sorted by loan ID, then inputs, stopping at gross. Unrecovered non-loan deductions carry forward while loan balances decrease only by actual recovery.
- The integration test reads the bank file in binary, splits on CRLF, requires an empty trailing split, verifies every remaining chunk is 80 ASCII bytes and reconciles detail counts and paise sums to the trailer and summary.
- IFSC with O instead of required zero is invalid: a positive payment is routed to cash and an exception is recorded. For zero paid, mode is none instead.

## Full test output

58 tests pass: all 42 board tests including the three golden statements, 8 additional edge/integration tests, 5 compare tests, and 3 certificate tests.

```text
test_bonus_at_exactly_the_threshold (test_bill.ComputeBillTests.test_bonus_at_exactly_the_threshold) ... ok
test_clonal_and_seedling_in_one_round_count_once (test_bill.ComputeBillTests.test_clonal_and_seedling_in_one_round_count_once) ... ok
test_rows_outside_the_cycle_are_ignored (test_bill.ComputeBillTests.test_rows_outside_the_cycle_are_ignored) ... ok
test_share_capital_365_day_boundary (test_bill.ComputeBillTests.test_share_capital_365_day_boundary) ... ok
test_share_capital_is_capped (test_bill.ComputeBillTests.test_share_capital_is_capped) ... ok
test_share_capital_two_percent (test_bill.ComputeBillTests.test_share_capital_two_percent) ... ok
test_short_gross_loans_and_carry_forward (test_bill.ComputeBillTests.test_short_gross_loans_and_carry_forward) ... ok
test_simple_bill_without_bonus (test_bill.ComputeBillTests.test_simple_bill_without_bonus) ... ok
test_enough_gross (test_bill.RecoverTests.test_enough_gross) ... ok
test_short_gross_follows_the_order (test_bill.RecoverTests.test_short_gross_follows_the_order) ... ok
test_half_paise_is_rounded_up (test_certificate.CertificateTests.test_half_paise_is_rounded_up) ... ok
test_ten_kg (test_certificate.CertificateTests.test_ten_kg) ... ok
test_zero_kg (test_certificate.CertificateTests.test_zero_kg) ... ok
test_added_and_removed (test_compare.CompareTests.test_added_and_removed) ... ok
test_due_changes_even_when_paid_is_same (test_compare.CompareTests.test_due_changes_even_when_paid_is_same) ... ok
test_identical (test_compare.CompareTests.test_identical) ... ok
test_missing_folder (test_compare.CompareTests.test_missing_folder) ... ok
test_one_grower_changed_and_amount_delta (test_compare.CompareTests.test_one_grower_changed_and_amount_delta) ... ok
test_new_grower_with_bad_ifsc_and_below_standard_leaf (test_golden.GoldenStatementTests.test_new_grower_with_bad_ifsc_and_below_standard_leaf) ... ok
test_regular_supplier_paid_by_bank (test_golden.GoldenStatementTests.test_regular_supplier_paid_by_bank) ... ok
test_short_gross_with_carry_forward (test_golden.GoldenStatementTests.test_short_gross_with_carry_forward) ... ok
test_collection_values_are_decimals (test_loaders_and_rates.LoaderTests.test_collection_values_are_decimals) ... ok
test_growers (test_loaders_and_rates.LoaderTests.test_growers) ... ok
test_above_the_chart_uses_the_top_row (test_loaders_and_rates.RateTests.test_above_the_chart_uses_the_top_row) ... ok
test_below_standard_flc (test_loaders_and_rates.RateTests.test_below_standard_flc) ... ok
test_exact_cells (test_loaders_and_rates.RateTests.test_exact_cells) ... ok
test_flc_rounds_down_and_moisture_rounds_up (test_loaders_and_rates.RateTests.test_flc_rounds_down_and_moisture_rounds_up) ... ok
test_wet_leaf_is_below_standard (test_loaders_and_rates.RateTests.test_wet_leaf_is_below_standard) ... ok
test_bad_cycle_id (test_money_and_cycle.CycleTests.test_bad_cycle_id) ... ok
test_bonus_threshold_rounds_up (test_money_and_cycle.CycleTests.test_bonus_threshold_rounds_up) ... ok
test_c1_and_c2 (test_money_and_cycle.CycleTests.test_c1_and_c2) ... ok
test_c3_in_a_30_day_month (test_money_and_cycle.CycleTests.test_c3_in_a_30_day_month) ... ok
test_c3_in_a_31_day_month (test_money_and_cycle.CycleTests.test_c3_in_a_31_day_month) ... ok
test_c3_in_february (test_money_and_cycle.CycleTests.test_c3_in_february) ... ok
test_default_pay_date (test_money_and_cycle.CycleTests.test_default_pay_date) ... ok
test_round_paise_classic_float_trap (test_money_and_cycle.MoneyTests.test_round_paise_classic_float_trap) ... ok
test_round_paise_half_up (test_money_and_cycle.MoneyTests.test_round_paise_half_up) ... ok
test_round_paise_of_a_pour (test_money_and_cycle.MoneyTests.test_round_paise_of_a_pour) ... ok
test_round_rupee (test_money_and_cycle.MoneyTests.test_round_rupee) ... ok
test_to_money (test_money_and_cycle.MoneyTests.test_to_money) ... ok
test_to_paise (test_money_and_cycle.MoneyTests.test_to_paise) ... ok
test_closed_loan_does_not_add_deduction (test_my_cases.MyCases.test_closed_loan_does_not_add_deduction) ... ok
test_february_leap_cycle (test_my_cases.MyCases.test_february_leap_cycle) ... ok
test_input_sales_without_leaf (test_my_cases.MyCases.test_input_sales_without_leaf) ... ok
test_invalid_cycle_no_traceback (test_my_cases.MyCases.test_invalid_cycle_no_traceback) ... ok
test_no_bank_payments (test_my_cases.MyCases.test_no_bank_payments) ... ok
test_pay_date_and_full_output_reconciles (test_my_cases.MyCases.test_pay_date_and_full_output_reconciles) ... ok
test_to_money_is_half_up (test_my_cases.MyCases.test_to_money_is_half_up) ... ok
test_two_loans_are_sorted_and_capped (test_my_cases.MyCases.test_two_loans_are_sorted_and_capped) ... ok
test_layout (test_payments_and_bankfile.BankFileTests.test_layout) ... ok
test_name_with_no_latin_letters (test_payments_and_bankfile.BankNameTests.test_name_with_no_latin_letters) ... ok
test_punctuation_becomes_spaces (test_payments_and_bankfile.BankNameTests.test_punctuation_becomes_spaces) ... ok
test_spaces_collapse_and_long_names_are_cut (test_payments_and_bankfile.BankNameTests.test_spaces_collapse_and_long_names_are_cut) ... ok
test_both_details_invalid (test_payments_and_bankfile.RouteTests.test_both_details_invalid) ... ok
test_cash_grower (test_payments_and_bankfile.RouteTests.test_cash_grower) ... ok
test_invalid_ifsc_falls_back_to_cash (test_payments_and_bankfile.RouteTests.test_invalid_ifsc_falls_back_to_cash) ... ok
test_nothing_to_pay (test_payments_and_bankfile.RouteTests.test_nothing_to_pay) ... ok
test_valid_bank_details_after_cleaning (test_payments_and_bankfile.RouteTests.test_valid_bank_details_after_cleaning) ... ok

----------------------------------------------------------------------
Ran 58 tests in 0.122s

OK

```
