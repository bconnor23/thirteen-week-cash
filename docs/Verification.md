# Local verification

Verified December 4, 2026. All data are synthetic.

| Check | Observed result |
| --- | --- |
| Core pytest suite | **60 passed** |
| Streamlit runtime suite | **1 module skipped** because Streamlit is unavailable; module contains eight scenario cases |
| Python compilation | App, package, documentation scripts and tests compiled successfully |
| Scenario engine | All eight toggle combinations reconcile cash, receivables and borrowing constraints |
| CLI | Combined stress export and complete weekly-close export generated successfully |
| XLSX round-trip | CSV and XLSX inputs produce the same forecast |
| Workbook checks | Cached ending cash matches Python; formulas, font colors, accounting formats and literal strings checked |
| Spreadsheet renderer | Ten worksheet views rendered; formula error search returned zero entries |
| Recalculation | Changed engine receipt snapshot flows through receipts and ending cash in formula summary |
| Screenshots | Base/stress workbook views rendered locally and inspected; all source/method views reviewed |
| Supplementary execution trace | 504 of 507 Python bytecode-associated source lines executed (99.4%); separate from coverage.py |
| Hosted CI / Ruff / native Excel | Configured or documented, **not run locally** |
| Dashboard browser capture | Blocked: local Chrome launch and computer-use browser host unavailable |

The local test command disabled pytest-cov options because the coverage plugin was unavailable.
The supplementary trace counted executed package lines; it is not represented as a coverage.py
report. CI installs the development dependencies, runs Ruff and pytest-cov with an 85% minimum,
and executes the real Streamlit AppTest suite on Python 3.11 and 3.12.

The checked-in PNGs show actual exported workbooks. The companion HTML files are separate
static previews generated from the same forecasting engine. Neither is presented as evidence
of a live Streamlit session. Screenshots were generated with a local spreadsheet renderer;
the repository's optional Playwright script can capture the HTML views in a browser-enabled
environment. No publication, deployment, push, or hosted CI run was performed.
