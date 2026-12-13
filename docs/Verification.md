# Local verification

## December 13, 2026

All checks used synthetic data on macOS with Python 3.9.6.

| Check | Observed result |
| --- | --- |
| Local package installation | Installed from source with development dependencies in a fresh virtual environment. `pip check` found no broken requirements. |
| `python -m pytest -q` | 80 passed, including all eight Streamlit AppTest cases. No skips. |
| pytest-cov | 98.94% package statement coverage against an 85% minimum |
| Installed command outside checkout | CSV and XLSX checks returned identical output and exit 0. A text amount returned exit 2 with the row and field. Source bytes and directory contents stayed unchanged. Normal forecast export succeeded. |
| `python -m ruff check --select E4,E7,E9,F .` | Passed the listed rules. Broader local lint settings also flag pre-existing style and loop-closure issues outside the preflight changes. |

No hosted CI workflow is included. Other Python versions, native Excel and
browser capture were outside this run.

## December 4, 2026 baseline

The original verification recorded the following observations before the
read-only check was added. The December 13 run supersedes its test counts.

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

The earlier environment lacked pytest-cov and Streamlit. The trace above
was a separate measurement. The checked-in PNGs show workbook exports rendered
locally. The HTML files are static previews generated from the same engine.
