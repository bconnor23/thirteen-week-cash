"""Portable lender package: cached formula outputs and auditable engine/source snapshots."""
from io import BytesIO

import pandas as pd
import xlsxwriter
from xlsxwriter.utility import xl_col_to_name

ACCOUNTING = '#,##0.0_);(#,##0.0);"–"_)'
NAVY, TEAL, BLUE = "#13263C", "#007F78", "#0000FF"


def export(result, variance=None, overlap=None):
    """Return XLSX bytes. Scenario/collection changes require a fresh engine run."""
    stream = BytesIO()
    wb = xlsxwriter.Workbook(stream, {"in_memory": True, "strings_to_formulas": False,
                                       "strings_to_urls": False})
    wb.set_properties({"title": "Northstar Distribution | 13-week cash forecast",
                       "author": "Brendan Connor", "comments": "Fictional synthetic portfolio demo"})
    base = {"font_name": "Arial", "font_size": 10, "font_color": "#000000"}
    label = wb.add_format(base)
    header = wb.add_format({**base, "bold": True, "bg_color": NAVY, "font_color": "white"})
    sub = wb.add_format({**base, "bold": True, "bg_color": "#E8EFF5"})
    title = wb.add_format({**base, "font_size": 21, "bold": True, "font_color": NAVY})
    note = wb.add_format({**base, "font_size": 9, "font_color": "#526275"})
    number = wb.add_format({**base, "num_format": ACCOUNTING, "align": "right"})
    hardcode = wb.add_format({**base, "num_format": ACCOUNTING, "align": "right", "font_color": BLUE})
    textinput = wb.add_format({**base, "font_color": BLUE})
    total = wb.add_format({**base, "num_format": ACCOUNTING, "align": "right", "bold": True,
                           "top": 1, "bg_color": "#E8EFF5"})
    datefmt = wb.add_format({**base, "num_format": "dd-mmm-yy", "align": "center",
                             "bg_color": NAVY, "font_color": "white", "bold": True})
    ratio = wb.add_format({**base, "num_format": '0.00"x"_);(0.00"x");"–"_)', "align": "right"})
    red = wb.add_format({"font_color": "#B42318", "bg_color": "#FEECE9"})

    def sheet(name, width=20):
        ws = wb.add_worksheet(name)
        ws.hide_gridlines(2)
        ws.set_default_row(19)
        ws.set_column(0, 0, 32)
        ws.set_column(1, 15, width)
        ws.freeze_panes(5, 1)
        ws.set_landscape()
        ws.set_paper(8)
        ws.fit_to_pages(1, 0)
        ws.set_margins(.3, .3, .4, .4)
        ws.set_footer("&LSynthetic demo | Brendan Connor&RPage &P of &N")
        return ws

    summary = sheet("Cash forecast", 13)
    summary.set_zoom(80)
    summary.write(0, 0, "NORTHSTAR DISTRIBUTION", title)
    summary.write(1, 0, "13-week cash forecast | USD in thousands except leverage", note)
    summary.write(2, 0, f"Scenario: {result.scenario.label} | All company data are synthetic", note)
    summary.write(3, 0, "Blue: supplied values. Black: formulas. Change scenarios in the app and regenerate.", note)
    keys = list(result.weeks.columns[1:])
    schedule = sheet("Engine snapshot", 17)
    schedule.write(0, 0, "ENGINE SNAPSHOT", title)
    schedule.write(1, 0, "Calculated by Python; frozen USD values, not editable model assumptions.", note)
    schedule.write(2, 0, "Sources and receipt events are included. Re-run the engine after changing inputs.", note)
    schedule.write(3, 0, f"Scenario: {result.scenario.label}", note)
    for c, name in enumerate(result.weeks.columns):
        schedule.write(4, c, name.replace("_", " ").title(), header)
    for r, row in enumerate(result.weeks.itertuples(index=False), 5):
        schedule.write_datetime(r, 0, row.week.to_pydatetime(), datefmt)
        for c, v in enumerate(row[1:], 1):
            schedule.write_number(r, c, float(v), hardcode)
    schedule.autofilter(4, 0, 17, len(keys))
    schedule.print_area(0, 0, 17, len(keys))
    rows = [("opening_cash", "Opening cash"), ("receipts", "Customer receipts"),
            ("vendors", "Vendor payments"), ("payroll", "Payroll and benefits"), ("opex", "Operating expenses"),
            ("principal", "Term principal"), ("interest", "Interest"), ("capex", "Capital expenditures"),
            ("disbursements", "Total disbursements"), ("pre_financing", "Cash before financing"),
            ("draw", "Revolver draws"), ("repayment", "Revolver repayments"), ("ending_cash", "Ending cash"),
            ("revolver", "Revolver outstanding"), ("term_debt", "Term debt outstanding"),
            ("eligible_ar", "Eligible receivables"), ("capacity", "Borrowing capacity"),
            ("availability", "Undrawn availability"), ("liquidity", "Total liquidity"),
            ("liquidity_headroom", "Liquidity covenant headroom"), ("leverage", "Net leverage (x)"),
            ("leverage_headroom", "Leverage headroom ($)"), ("overadvance", "Overadvance"),
            ("funding_gap", "Minimum cash shortfall")]
    rowmap = {k: r+6 for r, (k, _) in enumerate(rows)}  # zero based row index
    totals = {"disbursements", "ending_cash", "liquidity", "liquidity_headroom", "leverage_headroom"}
    summary.write(4, 0, "Week commencing", header)
    for r, (key, caption) in enumerate(rows, 6):
        summary.write(r, 0, caption, sub if key in totals else label)
    for c, record in enumerate(result.weeks.to_dict("records"), 1):
        letter = xl_col_to_name(c)
        summary.write_datetime(4, c, record["week"].to_pydatetime(), datefmt)

        def ref(key):
            return f"{letter}{rowmap[key]+1}"

        for key, _ in rows:
            formula = f"='Engine snapshot'!{xl_col_to_name(keys.index(key)+1)}{c+5}"
            if key != "leverage":
                formula += "/1000"
            if key == "opening_cash" and c > 1:
                formula = f"={xl_col_to_name(c-1)}{rowmap['ending_cash']+1}"
            if key == "disbursements":
                formula = f"=SUM({ref('vendors')}:{ref('capex')})"
            if key == "pre_financing":
                formula = f"={ref('opening_cash')}+{ref('receipts')}-{ref('disbursements')}"
            if key == "ending_cash":
                formula = f"={ref('pre_financing')}+{ref('draw')}-{ref('repayment')}"
            if key == "availability":
                formula = f"=MAX(0,{ref('capacity')}-{ref('revolver')})"
            if key == "liquidity":
                formula = f"={ref('ending_cash')}+{ref('availability')}"
            value = record[key] / (1 if key == "leverage" else 1000)
            fmt = ratio if key == "leverage" else total if key in totals else number
            summary.write_formula(rowmap[key], c, formula, fmt, value)
    for key in ("liquidity_headroom", "leverage_headroom"):
        summary.conditional_format(rowmap[key], 1, rowmap[key], 13,
                                   {"type": "cell", "criteria": "<", "value": 0, "format": red})
    for key in ("funding_gap", "overadvance"):
        summary.conditional_format(rowmap[key], 1, rowmap[key], 13,
                                   {"type": "cell", "criteria": ">", "value": 0, "format": red})
    chart = wb.add_chart({"type": "line"})
    for key, caption, color in [("ending_cash", "Ending cash", TEAL), ("liquidity", "Total liquidity", NAVY)]:
        chart.add_series({"name": caption, "categories": ["Cash forecast", 4, 1, 4, 13],
                          "values": ["Cash forecast", rowmap[key], 1, rowmap[key], 13],
                          "line": {"color": color, "width": 2.5}})
    chart.set_title({"name": "Liquidity outlook"})
    chart.set_y_axis({"name": "USD in thousands", "major_gridlines": {"visible": True}})
    chart.set_legend({"position": "bottom"})
    chart.set_size({"width": 1100, "height": 290})
    summary.insert_chart(32, 0, chart)
    summary.print_area(0, 0, 47, 13)
    summary.repeat_rows(0, 4)

    def table(name, data, description):
        ws = sheet(name)
        ws.write(0, 0, name.upper(), title)
        ws.write(1, 0, description, note)
        ws.write(2, 0, f"Scenario: {result.scenario.label}", note)
        for c, col in enumerate(data.columns):
            ws.write(4, c, col.replace("_", " ").title(), header)
        for r, values in enumerate(data.itertuples(index=False, name=None), 5):
            for c, v in enumerate(values):
                if isinstance(v, pd.Timestamp):
                    ws.write_datetime(r, c, v.to_pydatetime(), datefmt)
                elif isinstance(v, (int, float)):
                    ws.write_number(r, c, v, hardcode)
                else:
                    ws.write_string(r, c, str(v), textinput)
        if len(data):
            ws.autofilter(4, 0, len(data)+4, len(data.columns)-1)
        ws.print_area(0, 0, max(5, len(data)+4), len(data.columns)-1)
        return ws

    if variance is not None:
        ws = table("Forecast variance", variance.drop(columns="favorable_variance"),
                   "USD. Positive variance is favorable; compares the closed week to its original forecast.")
        ws.write(4, 3, "Favorable variance", header)
        for r, record in enumerate(variance.to_dict("records"), 5):
            formula = f"=B{r+1}-C{r+1}" if record["metric"] == "disbursements" else f"=C{r+1}-B{r+1}"
            ws.write_formula(r, 3, formula, number, record["favorable_variance"])
        ws.set_column(3, 3, 22)
        ws.print_area(0, 0, 8, 3)
    if overlap is not None:
        table("Forecast changes", overlap, "USD. Current minus prior ending cash for the twelve overlapping weeks.")
    table("Receipt events", result.receipts, "USD. Each cohort installment includes events beyond week 13.")
    for name, data in result.inputs.tables.items():
        table(name.upper(), data, "Source: deterministic fictional Northstar Distribution data. Amounts in USD.")
    ws = sheet("Methodology")
    ws.set_column(0, 0, 115)
    for r, text in enumerate([
        "METHOD AND REVIEW NOTES",
        "Northstar Distribution is fictional. $80M annual revenue. No client information or external connections.",
        "Weeks run Monday through Sunday. Transactions at next Monday belong to the following week.",
        "AR curves: core 80% on due date / 20% +7d; slow 40% / 40% +14d / 20% +28d.",
        "Watch: 20% on due date / 40% +21d / 30% +49d; 10% remains uncollected. Watch AR is ineligible.",
        "Past collection events are clamped to snapshot start. DSO shock shifts all outstanding/new receipts +10d.",
        "New sales: annual revenue / 52, 65% core / 25% slow / 10% watch, invoiced each Monday on net-30.",
        "Vendor payments: opening AP plus net-30 purchases for new sales at 1 minus gross margin.",
        "Borrowing capacity = max(0, min(facility, 85% eligible AR + 50% inventory - reserve)).",
        "Eligible AR excludes watch and balances >90 days past due. Inventory held constant; no concentration limits.",
        "Draws target minimum cash subject to capacity; excess cash repays revolver. Uncured overadvance is flagged.",
        "Weekly revolver interest uses beginning debt and rate / 52. Term principal and interest use supplied dates.",
        "Net leverage = (term debt + revolver - positive cash) / scenario EBITDA. Threshold tested each week.",
        "Downside EBITDA = LTM EBITDA plus annual revenue change times gross margin. Illustrative pro forma proxy.",
        "Liquidity covenant = cash + undrawn availability. Leverage headroom = EBITDA x max leverage - net debt.",
        "No tax, seasonal sales, daily intraweek borrowing or legally interpreted covenant definitions are modeled.",
        "Blue numeric values are supplied snapshots; black formulas recalculate the cash bridge and summary totals.",
        "Collection timing, eligibility and scenario changes require regeneration in the app/CLI; workbook is an export.",
        "Lender discussion format only. Obtain treasury and credit-agreement review before any real-world use.",
    ]):
        ws.write(r, 0, text, title if r == 0 else note)
    wb.close()
    return stream.getvalue()
