# Contributing

Use a fresh virtual environment and run these commands from the checkout.

```bash
python -m pip install -e '.[dev]'
cashflow --check --input examples
python -m pytest -q
python -m ruff check --select E4,E7,E9,F .
```

For an input bug, share the smallest fictional example that reproduces it, the
command, expected result, actual result and package versions. Keep real ledgers,
workbooks, local paths, credentials and screenshots of client data out of issues
and commits. Aggregate balances can also be sensitive.

Keep a pull request focused on one behavior. Include a regression test and
update the relevant example or documentation. For validation changes, exercise
both file formats and check that failures reveal no cell contents. For cash
timing changes, include a hand-calculated week boundary and reconcile beginning
cash plus movements to ending cash. Explain any changed example totals.
