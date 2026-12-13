# thirteen-week-cash

**A weekly liquidity operating tool for PE-backed lower-middle-market companies.**

Built by **Brendan Connor** for his AI finance consulting portfolio. Thirteen turns AR/AP agings,
payroll calendars, scheduled debt service and opening cash into a transparent cash forecast,
borrowing-base view and weekly lender reporting package. No LLM is needed to calculate cash:
the model is deterministic, reviewable and runs locally.

**Portfolio demonstration:** Northstar Distribution is an entirely fictional $80M distributor.
Every customer, vendor, invoice, balance and actual is synthetic. No client data, credentials,
bank connections, tracking integrations or paid APIs are included. This repository was prepared
locally; no deployment or publication is required.

![Base case cash forecast workbook, rendered locally](docs/Cash%20Outlook.png)

*Locally rendered screenshot of the exported base-case workbook. The interactive Streamlit
app provides scenario controls, source uploads and downloads. Offline dashboard previews are
also included in [base HTML](docs/Cash%20Outlook.html) and [stress HTML](docs/Stress%20Case.html).*

## What an operating team can do

- **Anticipate liquidity pressure.** Build thirteen Monday–Sunday periods, distinguish operating
  cash from revolver funding, and surface minimum-cash shortfalls instead of inventing financing.
- **Model collections explicitly.** Schedule opening AR and new sales using core, slow and
  watch customer cohorts, retaining beyond-horizon receipts and uncollected watch balances.
- **Understand credit constraints.** Recompute eligible AR, borrowing capacity, undrawn
  availability, overadvances, net leverage and dollar covenant headroom every week.
- **Stress timing and demand.** Combine DSO +10 days, revenue −15%, and a four-week capex delay.
  The same engine calculates all eight combinations; opening AR is unaffected by revenue changes.
- **Close and refresh weekly.** Preserve the original forecast, reconcile one week of actual cash,
  compare favorable/unfavorable variances, and rebuild thirteen weeks from refreshed source files.
- **Share a lender discussion package.** Export a styled workbook with a cash bridge, liquidity
  chart, weekly borrowing/covenant detail, receipt-event audit trail and original input tables.

## Start in three commands

Python 3.11 or 3.12 recommended (package requires Python 3.9+).

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

## Check a snapshot before forecasting

From the repository root, try either version of the same fictional snapshot.

```bash
cashflow --check --input examples
cashflow --check --input examples/Inputs.xlsx
```

Compare the output with your source reports. Both examples have 90 receivables
totaling $10,350,000 and 70 payables totaling $6,300,000. Of the receivables,
48 were due before the first Monday. Those balances are still open. Counts use
the source dates before collection delays or other scenario adjustments. The
window includes the first Monday and the thirteenth Sunday. Totals include
all rows, even those outside the window. Check empty schedules against your
calendar. A pass cannot detect omitted invoices or prove that balances reconcile.

The check reads the six source tables and exits without running a forecast,
creating an output directory or changing inputs. Exit code 0 means validation
passed. Exit code 2 means the check failed. Fix the first reported issue and
rerun. For example, change the first amount in a **copy** of `ar.csv` to
`-1` and check that folder. The expected diagnostic is

```text
Input error: ar row 2, amount: enter a finite nonnegative number
```

Row 1 is the header. CSV rows count logical records, including blank rows.
Unreadable files may only have file-level guidance. The check omits record
identifiers and names. Treat dates and aggregate totals as sensitive.
Run demo generation, scenario flags and weekly close separately.

See [Contributing](CONTRIBUTING.md) for tests and safe issue examples.

## Run the forecast

Launch the dashboard from the repository root:

```bash
streamlit run app.py --server.address 127.0.0.1
```

The synthetic company loads automatically. Toggle a case, inspect liquidity and covenants, then
download the workbook or save `Forecast.csv` for the next weekly close. Upload either
`examples/Inputs.xlsx` or the six base CSV files together to exercise input validation.
Uploads are processed in the local app session; the application does not write uploaded inputs
to disk. CLI outputs are explicitly saved to the chosen directory.

Batch exports use the same model:

```bash
cashflow --input examples --output outputs
cashflow --input examples/Inputs.xlsx --dso --downside --delay-capex --output 'outputs/Stress Case'
```

## Open the supplied lender packages

| File | Purpose |
| --- | --- |
| [Base case workbook](examples/Cash%20Forecast.xlsx) | Full thirteen-week forecast, source records and method notes |
| [Combined stress workbook](examples/Stress%20Forecast.xlsx) | All three scenario toggles applied |
| [Weekly close workbook](examples/Weekly%20Close.xlsx) | Closed-week variance plus twelve overlapping forecast weeks |
| [Input template](examples/Inputs.xlsx) | The six input tables in one upload-ready workbook |
| [Actuals](examples/Actuals.csv) | One synthetic closed week: receipts $50k lower, disbursements $25k higher |

Excel conventions: Arial 10, navy headers, hidden gridlines, frozen labels, right-aligned
numbers, consistent decimals, parentheses for negatives and reserved closing-parenthesis space
for positives. Numeric inputs and supplied engine snapshots are blue; Excel formulas are black.
Amounts are USD thousands on the cash forecast and USD on the source/detail schedules.

**Workbook behavior:** collection curves, eligibility and scenarios are calculated in Python.
Excel contains their frozen engine snapshot plus live summary formulas with cached values for
viewers that do not recalculate. Source edits inside the export do **not** regenerate the model.
Change inputs/scenarios in the app or CLI and re-export. It is an auditable reporting package,
not a standalone Excel replacement for the forecasting engine.

![Combined stress workbook with negative leverage headroom, rendered locally](docs/Stress%20Case.png)

## Input contract

Supply a CSV directory containing these six filenames, or one XLSX with the corresponding
lowercase sheet names. All tables, including empty optional schedules with headers, are required.
Dates use `YYYY-MM-DD`; XLSX native date cells also work. Amounts are **USD**, positive gross
amounts, with no embedded symbols or thousands separators. Returns, credits and FX are outside scope.

| Table / filename | Required columns | Meaning |
| --- | --- | --- |
| `ar.csv` / `ar` | `id,customer,cohort,due_date,amount` | Outstanding invoice balance at start of week; cohort = `core`, `slow`, `watch` |
| `ap.csv` / `ap` | `id,vendor,due_date,amount` | Unpaid prior purchase balances; overdue invoices paid in week one |
| `payroll.csv` / `payroll` | `id,date,amount` | Cash payroll including employer taxes/benefits |
| `debt.csv` / `debt` | `id,date,principal,interest` | Term debt cash service; revolver interest calculated separately |
| `capex.csv` / `capex` | `id,date,amount` | Planned capital expenditure cash dates |
| `settings.csv` / `settings` | `key,value` | Opening balances, operating drivers, facility and covenant settings |

IDs must be unique within a table. Blank values, unknown cohorts, invalid dates, negative
payments, nonfinite amounts, non-Monday starts and inconsistent debt schedules fail validation.
All settings keys are mandatory; unknown keys are rejected. Settings and opening balances apply
immediately before the first Monday's activity. See the complete [settings template](examples/settings.csv).

| Setting group | Keys |
| --- | --- |
| Snapshot | `start_date`, `opening_cash`, `opening_revolver`, `opening_term_debt` |
| Revolver | `facility_limit`, `reserve`, `eligible_inventory`, `ar_advance`, `inventory_advance`, `revolver_rate` |
| Liquidity / covenants | `minimum_cash`, `minimum_liquidity`, `max_leverage`, `ltm_ebitda` |
| Operations | `annual_revenue`, `gross_margin`, `weekly_opex`, `sales_terms_days` |

## Model mechanics and boundaries

1. **Receipt events:** core = 80% on due date / 20% +7 days; slow = 40% / 40% +14 / 20% +28;
   watch = 20% / 40% +21 / 30% +49. The final 10% of watch balances remains uncollected.
   Past expected collection dates clamp to snapshot start, then DSO shock adds ten days.
   This is a conservative, explicit snapshot convention, not a fitted survival model.
2. **New trade:** sales = annual revenue / 52, invoiced each Monday, split 65% core / 25% slow /
   10% watch on configurable net terms (30 days by default). New purchases = sales × (1 − gross
   margin), paid net-30. Opening AP covers purchases before the snapshot. Scheduled payroll,
   opex, capex and term service add to vendor disbursements. All dates bucket into `[Monday, next Monday)`.
3. **Borrowing base:** `max(0, min(facility limit, eligible AR × AR advance + eligible inventory ×
   inventory advance − reserve))`. Eligibility excludes watch AR and invoices >90 days past due.
   Invoice-level residuals reflect collections and new sales; inventory stays constant.
4. **Financing:** cash before financing = opening cash + receipts − disbursements. Draw only
   enough to target minimum cash, capped at capacity less opening revolver. Sweep excess cash
   to repay revolver. No draw and repayment occur together. Overadvance and cash shortfall remain
   visible if cash cannot cure them. Interest uses beginning revolver × annual rate / 52.
5. **Illustrative covenants:** liquidity = ending cash + availability. Net leverage = (term debt +
   revolver − positive cash) / scenario EBITDA. Liquidity headroom subtracts the required floor;
   leverage dollar headroom = EBITDA × maximum leverage − net debt. Revenue downside changes
   pro forma annual EBITDA by lost annual revenue × gross margin, rather than claiming to
   forecast reported LTM EBITDA. Nonpositive scenario EBITDA fails explicitly rather than producing
   an undefined leverage ratio. Tests run weekly for visibility; actual lender test dates differ.

No daily intraperiod cash timing, seasonal sales, taxes, multiple currencies, concentration
limits, inventory roll-forward, letters of credit, changing interest rates, recovery on bad debt,
or legal credit-agreement definitions are modeled. Validate assumptions and covenant definitions
with treasury and the lender before adapting this demo to a real company. Collection curves and
new-sales cohort mix are explicit constants in `cashflow/inputs.py`; customize them there.

## Weekly close and roll-forward

Use a saved prior `Forecast.csv`, **one** actuals row, and a **new** source snapshot dated exactly
seven days later. Actuals columns:

```csv
week,receipts,disbursements,draw,repayment,ending_cash,term_debt
```

The closing cash bridge must reconcile within one cent. Refreshed opening cash, revolver and
term debt must match actual closing balances; stale opening inputs are rejected. Refresh AR/AP
and calendars for real remaining balances—shifting old aggregate weeks is insufficient.
Fresh snapshots reapply the cohort curve to each remaining balance; no invoice installment
state is carried across snapshots. Use this assumption when interpreting forecast changes.

```bash
cashflow --input 'examples/Next Week' \
  --prior examples/Forecast.csv --actuals examples/Actuals.csv \
  --output 'outputs/Weekly Close'
```

Variance is actual minus forecast for receipts and closing cash; forecast minus actual for
disbursements. Positive means favorable. The supplied example yields **($50k)** receipts,
**($25k)** disbursements and **($75k)** closing cash variances. The refreshed forecast extends a
new thirteenth week and separately reports current-minus-prior ending cash for twelve overlaps.
The prior forecast is never mutated. The Streamlit sidebar supports the same workflow.

## Verification and reproducibility

```bash
python -m pytest       # model, input, workbook, CLI and Streamlit AppTest checks
python -m ruff check --select E4,E7,E9,F .
python docs/build.py   # rebuild all synthetic examples and static preview HTML
python -m playwright install chromium
python docs/capture.py # capture optional HTML dashboard previews as separate PNGs
```

Tests include hand-calculated collection timing, independent AR and cash reconciliations,
all eight scenarios, capacity caps, overadvances, cash shortfalls, credit thresholds, invalid
inputs, actuals rebasing, immutable priors, CSV/XLSX parity, formula-injection safety and workbook
formula caches/styles. The local suite enforces at least 85% package coverage.

**Verified December 13, 2026** on macOS with Python 3.9.6. The package installed
from source and all 80 tests passed, including eight Streamlit AppTest scenarios.
Package coverage reached 98.94%. The installed CLI checked both example formats,
rejected a malformed amount and exported a forecast outside the checkout.
See [verification details](docs/Verification.md) for scope and limitations.

This repository has no hosted CI workflow. Native Excel, browser capture and
other Python versions were outside this run. The screenshots show workbook
exports rendered locally. The HTML previews are generated separately.

## Architecture

```text
CSV / XLSX → validated source contracts → daily receipt events
                                       → weekly cash / debt / borrowing-base engine
                                       → Streamlit dashboard + XLSX + forecast CSV
Prior forecast + actuals + refreshed sources → variance + new 13-week forecast
```

`cashflow/inputs.py` owns contracts; `model.py` owns calculations; `workbook.py` owns presentation;
`demo.py` owns synthetic data. `app.py` and `cli.py` use these shared components.
`preview.py` produces the static documentation view. No source data are fetched externally.
Excel string cells are written literally to prevent supplied text being treated as formulas.
For adaptations, keep real inputs in ignored `private/` and outputs in ignored `outputs/`.

MIT licensed. This is an implementation demonstration for consulting discussions, with no
claim of client deployment, lender certification or realized performance improvements.
