"""Rebuild all synthetic examples, lender packages and HTML screenshot sources."""
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402
import xlsxwriter  # noqa: E402

from cashflow.demo import write_demo  # noqa: E402
from cashflow.inputs import MIX, validate  # noqa: E402
from cashflow.model import Scenario, forecast, roll_forward  # noqa: E402
from cashflow.workbook import export  # noqa: E402
from cashflow.preview import render  # noqa: E402


def build(root):
    examples = root / "examples"
    data = write_demo(examples)
    base = forecast(data)
    base.weeks.to_csv(examples / "Forecast.csv", index=False, date_format="%Y-%m-%d")
    (examples / "Cash Forecast.xlsx").write_bytes(export(base))
    stress = forecast(data, Scenario(10, -.15, 4))
    (examples / "Stress Forecast.xlsx").write_bytes(export(stress))
    # Real input template, distinct from the reporting workbook. Neutralize formula-like source text.
    wb = xlsxwriter.Workbook(examples / "Inputs.xlsx", {"strings_to_formulas": False})
    datefmt = wb.add_format({"num_format": "yyyy-mm-dd"})
    for name, table in data.tables.items():
        ws = wb.add_worksheet(name)
        ws.write_row(0, 0, table.columns.tolist())
        ws.set_column(0, len(table.columns)-1, 22)
        for r, values in enumerate(table.itertuples(index=False, name=None), 1):
            for c, v in enumerate(values):
                if isinstance(v, pd.Timestamp):
                    ws.write_datetime(r, c, v.to_pydatetime(), datefmt)
                else:
                    ws.write(r, c, v)
    wb.close()
    # Demonstrate a complete source refresh. Actual receipts are $50k below forecast,
    # disbursements $25k above; adjust open AR/AP by those actual deviations.
    p = base.weeks.iloc[0]
    actual = pd.DataFrame([dict(week=p.week, receipts=p.receipts-50_000, disbursements=p.disbursements+25_000,
                                draw=p.draw, repayment=p.repayment, ending_cash=p.ending_cash-75_000,
                                term_debt=p.term_debt)])
    actual.to_csv(examples / "Actuals.csv", index=False, date_format="%Y-%m-%d")
    start = p.week + pd.Timedelta(days=7)
    tables = deepcopy(data.tables)
    collected = base.receipts.loc[base.receipts.date < start].groupby("invoice").amount.sum()
    ar = tables["ar"]
    ar["amount"] -= ar.id.map(collected).fillna(0)
    ar = ar.loc[ar.amount > .001].copy()
    ar.loc[ar.index[0], "amount"] += 50_000
    for cohort, share in MIX.items():
        ar.loc[len(ar)+1000] = [f"SALES-W1-{cohort}", "New sales cohort", cohort,
                               p.week+pd.Timedelta(days=30), data.settings["annual_revenue"]/52*share]
    tables["ar"] = ar.reset_index(drop=True)
    ap = tables["ap"].loc[tables["ap"].due_date >= start].copy()
    ap.loc[ap.index[0], "amount"] -= 25_000
    ap.loc[len(ap)+1000] = ["BUY-W1", "New purchases", p.week+pd.Timedelta(days=30),
                            data.settings["annual_revenue"]/52*(1-data.settings["gross_margin"])]
    tables["ap"] = ap.reset_index(drop=True)
    for name in ["payroll", "debt", "capex"]:
        tables[name] = tables[name].loc[tables[name].date >= start]
    updates = dict(start_date=start.date().isoformat(), opening_cash=p.ending_cash-75_000,
                   opening_revolver=p.revolver, opening_term_debt=p.term_debt)
    for key, value in updates.items():
        tables["settings"].loc[tables["settings"].key == key, "value"] = value
    refreshed = validate(tables)
    nextweek = examples / "Next Week"
    nextweek.mkdir(exist_ok=True)
    for name, table in refreshed.tables.items():
        table.to_csv(nextweek / f"{name}.csv", index=False, date_format="%Y-%m-%d")
    rolled, variance, overlap = roll_forward(base.weeks, refreshed, actual)
    (examples / "Weekly Close.xlsx").write_bytes(export(rolled, variance, overlap))
    variance.to_csv(examples / "Variance.csv", index=False)
    for name, result in [("Cash Outlook", base), ("Stress Case", stress)]:
        (root / "docs" / f"{name}.html").write_text(render(result), encoding="utf-8")
    print("Rebuilt synthetic source snapshots, input template, forecasts, weekly close and HTML previews.")


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[1])
