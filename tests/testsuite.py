"""Independent numerical controls, contract failures, scenarios, closes, export and CLI."""
from copy import deepcopy
from io import BytesIO

import numpy as np
import openpyxl
import pandas as pd
import pytest

from cashflow.cli import main
from cashflow.demo import synthetic, write_demo
from cashflow.inputs import COHORTS, load, load_uploads, validate
from cashflow.model import Scenario, forecast, roll_forward
from cashflow.workbook import ACCOUNTING, export


def change(data=None, **settings):
    tables = deepcopy((data or synthetic()).tables)
    for key, value in settings.items():
        tables["settings"].loc[tables["settings"].key == key, "value"] = value
    return validate(tables)


def small():
    tables = deepcopy(synthetic().tables)
    for name in ["ar", "ap", "payroll", "debt", "capex"]:
        tables[name] = tables[name].iloc[:0]
    return change(validate(tables), annual_revenue=0, weekly_opex=0, opening_revolver=0,
                  opening_cash=1_000_000, revolver_rate=0)


def close_package():
    data = synthetic()
    prior = forecast(data).weeks
    p = prior.iloc[0]
    receipts, disb = p.receipts-50_000, p.disbursements+25_000
    cash = p.opening_cash+receipts-disb+p.draw-p.repayment
    actual = pd.DataFrame([dict(week=p.week, receipts=receipts, disbursements=disb, draw=p.draw,
                                repayment=p.repayment, ending_cash=cash, term_debt=p.term_debt)])
    tables = deepcopy(data.tables)
    start = p.week+pd.Timedelta(days=7)
    for name in ["payroll", "debt", "capex"]:
        tables[name] = tables[name].loc[tables[name].date >= start]
    # Opening balances and schedules are a refreshed snapshot, not a shift of old weekly totals.
    settings = dict(start_date=start.date().isoformat(), opening_cash=cash,
                    opening_revolver=p.revolver, opening_term_debt=p.term_debt)
    for key, value in settings.items():
        tables["settings"].loc[tables["settings"].key == key, "value"] = value
    return prior, validate(tables), actual


def test_demo_reproducible_and_80m():
    a, b = synthetic(), synthetic()
    assert a.settings["annual_revenue"] == 80_000_000
    for key in a.tables:
        pd.testing.assert_frame_equal(a.tables[key], b.tables[key])


def test_csv_and_xlsx_roundtrip(tmp_path):
    original = write_demo(tmp_path)
    read = load(tmp_path)
    for name in original.tables:
        pd.testing.assert_frame_equal(original.tables[name], read.tables[name])
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="xlsxwriter") as writer:
        for name, table in original.tables.items():
            table.to_excel(writer, sheet_name=name, index=False)
    buffer.seek(0)
    loaded = load(buffer.getvalue())
    np.testing.assert_allclose(forecast(loaded).weeks.receipts, forecast(original).weeks.receipts)


def test_upload_csv_and_xlsx(tmp_path):
    write_demo(tmp_path)
    files = []
    for file in tmp_path.glob("*.csv"):
        stream = BytesIO(file.read_bytes())
        stream.name = file.name
        files.append(stream)
    assert load_uploads(files).settings["opening_cash"] == 1_500_000
    with pytest.raises(ValueError, match="duplicate"):
        load_uploads([files[0], files[0]])
    # A real template workbook uses the input contract rather than exported report tab names.
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="xlsxwriter") as writer:
        for name, table in synthetic().tables.items():
            table.to_excel(writer, sheet_name=name, index=False)
    buf.seek(0)
    buf.name = "Inputs.xlsx"
    assert load_uploads([buf]).settings["annual_revenue"] == 80_000_000


@pytest.mark.parametrize("table", ["ar", "ap", "payroll", "debt", "capex", "settings"])
def test_missing_columns(table):
    tables = deepcopy(synthetic().tables)
    tables[table] = tables[table].drop(columns=tables[table].columns[0])
    with pytest.raises(ValueError, match="required columns"):
        validate(tables)


@pytest.mark.parametrize("problem", ["negative", "nan", "inf", "text", "blank", "duplicate", "date", "cohort"])
def test_reject_corrupt_ar(problem):
    tables = deepcopy(synthetic().tables)
    if problem in ["negative", "nan", "inf", "text"]:
        tables["ar"]["amount"] = tables["ar"].amount.astype(object)
        tables["ar"].loc[0, "amount"] = {"negative": -1, "nan": np.nan, "inf": np.inf, "text": "oops"}[problem]
    elif problem == "blank":
        tables["ar"].loc[0, "id"] = " "
    elif problem == "duplicate":
        tables["ar"].loc[1, "id"] = tables["ar"].loc[0, "id"]
    elif problem == "date":
        tables["ar"]["due_date"] = tables["ar"].due_date.astype(object)
        tables["ar"].loc[0, "due_date"] = "not a date"
    else:
        tables["ar"].loc[0, "cohort"] = "unknown"
    with pytest.raises(ValueError):
        validate(tables)


@pytest.mark.parametrize("key,value", [("start_date", "2027-01-05"), ("ar_advance", 1.1),
    ("ltm_ebitda", 0), ("weekly_opex", -1), ("minimum_cash", float("inf")),
    ("sales_terms_days", 2.5), ("opening_revolver", 11_000_000), ("start_date", "invalid")])
def test_reject_invalid_settings(key, value):
    with pytest.raises(ValueError):
        change(**{key: value})


def test_reject_missing_unknown_settings_and_stale_schedule():
    tables = deepcopy(synthetic().tables)
    tables["settings"].loc[0, "key"] = "unexpected"
    with pytest.raises(ValueError, match="exactly match"):
        validate(tables)
    tables = deepcopy(synthetic().tables)
    tables["payroll"].loc[0, "date"] = pd.Timestamp("2026-01-01")
    with pytest.raises(ValueError, match="precede"):
        validate(tables)
    with pytest.raises(ValueError, match="principal exceeds"):
        change(opening_term_debt=1)


def test_hand_calculated_cohort_and_week_cutoff():
    data = small()
    data.tables["ar"] = pd.DataFrame([["ONE", "Test", "core", pd.Timestamp("2027-01-04"), 100]],
                                      columns=data.tables["ar"].columns)
    result = forecast(data)
    assert result.weeks.receipts.tolist() == [80, 20] + [0]*11
    assert result.weeks.total_ar.iloc[0] == 20
    assert result.weeks.total_ar.iloc[1] == 0
    assert result.weeks.eligible_ar.iloc[0] == 20


def test_overdue_watch_haircut_and_eligibility():
    data = small()
    data.tables["ar"] = pd.DataFrame([["ONE", "Test", "watch", pd.Timestamp("2026-10-01"), 100]],
                                      columns=data.tables["ar"].columns)
    result = forecast(data)
    assert result.weeks.receipts.sum() == pytest.approx(90)
    assert result.weeks.total_ar.iloc[-1] == pytest.approx(10)
    assert result.weeks.eligible_ar.sum() == 0


@pytest.mark.parametrize("dso", [0, 10])
@pytest.mark.parametrize("revenue", [0, -.15])
@pytest.mark.parametrize("capex", [0, 4])
def test_all_scenarios_reconcile(dso, revenue, capex):
    result = forecast(synthetic(), Scenario(dso, revenue, capex))
    w, s = result.weeks, result.inputs.settings
    assert len(w) == 13
    assert w.week.diff().iloc[1:].eq(pd.Timedelta(days=7)).all()
    np.testing.assert_allclose(w.ending_cash, w.opening_cash+w.receipts-w.disbursements+w.draw-w.repayment)
    np.testing.assert_allclose(w.opening_cash.iloc[1:], w.ending_cash.iloc[:-1])
    np.testing.assert_allclose(w.disbursements, w[["vendors", "payroll", "opex", "principal", "interest", "capex"]].sum(axis=1))
    np.testing.assert_allclose(w.availability, np.maximum(0, w.capacity-w.revolver))
    np.testing.assert_allclose(w.liquidity_headroom, w.ending_cash+w.availability-s["minimum_liquidity"])
    assert (w.revolver >= -1e-6).all() and (w.revolver <= s["facility_limit"]+1e-6).all()
    assert ((w.draw == 0) | (w.repayment == 0)).all()
    assert w.receipts.sum() <= result.receipts.amount.sum()
    assert np.isfinite(w.drop(columns="week").values).all()
    # Independent receivables control: initial AR + sales to date - receipts to date.
    sales = s["annual_revenue"]/52*(1+revenue)
    np.testing.assert_allclose(w.total_ar, result.inputs.tables["ar"].amount.sum()+np.arange(1, 14)*sales-w.receipts.cumsum())
    cap = np.minimum(s["facility_limit"], w.eligible_ar*s["ar_advance"]+
                     s["eligible_inventory"]*s["inventory_advance"]-s["reserve"]).clip(lower=0)
    np.testing.assert_allclose(w.capacity, cap)
    debt = s["opening_term_debt"]-w.principal.cumsum()
    ebitda = s["ltm_ebitda"]+s["annual_revenue"]*revenue*s["gross_margin"]
    np.testing.assert_allclose(w.leverage_headroom,
                               s["max_leverage"]*ebitda-(debt+w.revolver-w.ending_cash.clip(lower=0)))


def test_scenario_effects_and_trailing_events():
    data = synthetic()
    base = forecast(data)
    dso = forecast(data, Scenario(dso_days=10))
    assert (dso.receipts.date-base.receipts.date).eq(pd.Timedelta(days=10)).all()
    assert dso.weeks.receipts.iloc[0] < base.weeks.receipts.iloc[0]
    assert dso.weeks.receipts.sum() <= base.weeks.receipts.sum()
    assert (base.receipts.date >= data.settings["start_date"]+pd.Timedelta(weeks=13)).any()
    down = forecast(data, Scenario(revenue_change=-.15))
    existing = base.receipts.invoice.str.startswith("AR-")
    np.testing.assert_allclose(base.receipts.loc[existing].amount, down.receipts.loc[existing].amount)
    np.testing.assert_allclose(down.receipts.loc[~existing].amount, base.receipts.loc[~existing].amount*.85)
    delay = forecast(data, Scenario(capex_delay_weeks=4))
    assert base.weeks.capex.iloc[6] == delay.weeks.capex.iloc[10] == 1_200_000
    assert delay.weeks.capex.iloc[6] == 0
    assert Scenario(10, -.15, 4).label == "DSO +10d / Revenue -15% / Capex +4w"


@pytest.mark.parametrize("kwargs", [{"dso_days": 7}, {"revenue_change": -.5}, {"capex_delay_weeks": 2}])
def test_bad_scenario(kwargs):
    with pytest.raises(ValueError):
        Scenario(**kwargs)


def test_funding_shortfall_never_invents_debt():
    data = change(small(), opening_cash=0, eligible_inventory=0, weekly_opex=100_000)
    w = forecast(data).weeks
    assert w.draw.sum() == 0
    assert w.ending_cash.iloc[0] == -100_000
    assert w.funding_gap.iloc[0] == 1_100_000
    assert w.availability.sum() == 0


def test_nonpositive_scenario_ebitda_fails_clearly():
    with pytest.raises(ValueError, match="scenario EBITDA"):
        forecast(change(ltm_ebitda=1_000_000), Scenario(revenue_change=-.15))


def test_90_day_eligibility_boundary():
    data = small()
    last_day = data.settings["start_date"]+pd.Timedelta(days=6)
    data.tables["ar"] = pd.DataFrame([
        ["A", "Test", "core", last_day-pd.Timedelta(days=90), 100],
        ["B", "Test", "core", last_day-pd.Timedelta(days=91), 100]], columns=data.tables["ar"].columns)
    w = forecast(data, Scenario(dso_days=10)).weeks
    assert w.total_ar.iloc[0] == 200
    assert w.eligible_ar.iloc[0] == 100


def test_documentation_preview_uses_computed_data():
    from cashflow.preview import render
    result = forecast(synthetic(), Scenario(10, -.15, 4))
    html = render(result)
    assert "Static documentation preview" in html
    assert "(6.6)" in html
    assert "Revenue -15%" in html
    assert html.count("<svg") == 1 and html.count("<tr") == 8


def test_overadvance_is_visible_and_excess_cash_sweeps():
    data = change(small(), opening_cash=1_000_000, opening_revolver=3_000_000, eligible_inventory=0)
    w = forecast(data).weeks
    assert w.overadvance.iloc[0] == 3_000_000
    assert w.availability.iloc[0] == 0
    w = forecast(change(data, opening_cash=5_000_000)).weeks
    assert w.repayment.iloc[0] == 3_000_000
    assert w.ending_cash.iloc[0] == 2_000_000
    assert w.revolver.iloc[0] == 0


def test_collection_weights_and_ap_no_double_count():
    assert sum(weight for _, weight in COHORTS["watch"]) == pytest.approx(.9)
    data = small()
    data.tables["ap"] = pd.DataFrame([["ONE", "Test", pd.Timestamp("2026-12-01"), 100]],
                                      columns=data.tables["ap"].columns)
    w = forecast(data).weeks
    assert w.vendors.sum() == w.vendors.iloc[0] == 100


def test_successful_weekly_close(tmp_path):
    prior, fresh, actual = close_package()
    untouched = prior.copy(deep=True)
    result, variance, overlap = roll_forward(prior, fresh, actual)
    assert result.weeks.opening_cash.iloc[0] == actual.ending_cash.iloc[0]
    assert len(result.weeks) == 13 and len(overlap) == 12
    assert variance.favorable_variance.tolist() == [-50_000, -25_000, -75_000]
    pd.testing.assert_frame_equal(prior, untouched)
    wb = openpyxl.load_workbook(BytesIO(export(result, variance, overlap)), data_only=True)
    assert wb["Forecast variance"]["D8"].value == -75_000
    assert "Forecast changes" in wb.sheetnames
    prior.to_csv(tmp_path / "Prior.csv", index=False)
    actual.to_csv(tmp_path / "Actuals.csv", index=False)
    source = tmp_path / "Next Week"
    source.mkdir()
    for name, table in fresh.tables.items():
        table.to_csv(source / f"{name}.csv", index=False, date_format="%Y-%m-%d")
    main(["--input", str(source), "--prior", str(tmp_path / "Prior.csv"),
          "--actuals", str(tmp_path / "Actuals.csv"), "--output", str(tmp_path / "Out")])
    assert (tmp_path / "Out" / "Variance.csv").exists()


@pytest.mark.parametrize("problem", ["length", "columns", "dates", "actualweek", "start", "bridge",
                                    "negative", "infinite", "balance", "facility"])
def test_close_rejects_bad_inputs(problem):
    prior, fresh, actual = close_package()
    if problem == "length":
        prior = prior.iloc[:12]
    elif problem == "columns":
        actual = actual.drop(columns="draw")
    elif problem == "dates":
        prior.loc[1, "week"] = prior.loc[0, "week"]
    elif problem == "actualweek":
        actual.loc[0, "week"] += pd.Timedelta(days=7)
    elif problem == "start":
        fresh.settings["start_date"] += pd.Timedelta(days=7)
    elif problem == "bridge":
        actual.loc[0, "ending_cash"] += 100
    elif problem == "negative":
        actual.loc[0, "receipts"] = -1
    elif problem == "infinite":
        actual.loc[0, "receipts"] = np.inf
    elif problem == "balance":
        fresh.settings["opening_cash"] += 100
    else:
        fresh.settings["facility_limit"] = 0
        actual.loc[0, "draw"] += 100
        actual.loc[0, "ending_cash"] += 100
    with pytest.raises(ValueError):
        roll_forward(prior, fresh, actual)


def test_workbook_cached_values_formulas_and_style():
    result = forecast(synthetic(), Scenario(10, -.15, 4))
    payload = export(result)
    formulas = openpyxl.load_workbook(BytesIO(payload), data_only=False)
    cached = openpyxl.load_workbook(BytesIO(payload), data_only=True)
    ws = formulas["Cash forecast"]
    assert ws.freeze_panes == "B6"
    assert not ws.sheet_view.showGridLines
    assert len(ws._charts) == 1
    assert ws["B19"].data_type == "f"
    assert ws["B19"].font.color.rgb == "FF000000"
    assert formulas["AR"]["E6"].font.color.rgb == "FF0000FF"
    assert ws["B19"].number_format == ACCOUNTING
    assert ws["B19"].alignment.horizontal == "right"
    assert ")" in ACCOUNTING and "_)" in ACCOUNTING
    np.testing.assert_allclose([cached["Cash forecast"].cell(19, c).value for c in range(2, 15)],
                               result.weeks.ending_cash/1000)
    for sheet in cached:
        for row in sheet:
            assert all(cell.data_type != "e" for cell in row)
    assert "Calculation" not in formulas.sheetnames


def test_formula_injection_is_text():
    data = synthetic()
    data.tables["ar"].loc[0, "customer"] = '=HYPERLINK("https://example.invalid","x")'
    wb = openpyxl.load_workbook(BytesIO(export(forecast(data))))
    assert wb["AR"]["B6"].data_type == "s"


def test_cli_demo_and_errors(tmp_path, capsys):
    source, out = tmp_path / "Data", tmp_path / "Output"
    main(["--demo", "--input", str(source), "--output", str(out), "--dso", "--downside", "--delay-capex"])
    assert (out / "Cash Forecast.xlsx").exists()
    assert len(pd.read_csv(out / "Forecast.csv")) == 13
    assert "Generated 13 weeks" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["--prior", "missing.csv"])
    with pytest.raises(SystemExit):
        main(["--input", str(tmp_path / "missing")])
