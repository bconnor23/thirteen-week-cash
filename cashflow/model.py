"""Daily event allocation, weekly liquidity bridge, and bounded revolver draws."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from cashflow.inputs import COHORTS, MIX, Inputs


@dataclass(frozen=True)
class Scenario:
    dso_days: int = 0
    revenue_change: float = 0
    capex_delay_weeks: int = 0

    def __post_init__(self):
        if self.dso_days not in (0, 10) or self.revenue_change not in (0, -.15):
            raise ValueError("Supported shocks: DSO +10 days and revenue -15%")
        if self.capex_delay_weeks not in (0, 4):
            raise ValueError("Supported capex delay: four weeks")

    @property
    def label(self):
        return " / ".join(x for x in ["DSO +10d" if self.dso_days else "",
                                     "Revenue -15%" if self.revenue_change else "",
                                     "Capex +4w" if self.capex_delay_weeks else ""] if x) or "Base case"


@dataclass
class Forecast:
    weeks: pd.DataFrame
    receipts: pd.DataFrame
    inputs: Inputs
    scenario: Scenario


def forecast(inputs, scenario=Scenario()):
    s, t = inputs.settings, inputs.tables
    start = s["start_date"]
    weeks = pd.date_range(start, periods=13, freq="7D")
    # Existing balances have no pre-snapshot collections: their supplied amounts are outstanding.
    invoices = [dict(id=r.id, cohort=r.cohort, due=r.due_date, amount=r.amount, issued=start)
                for r in t["ar"].itertuples()]
    weekly_sales = s["annual_revenue"] / 52 * (1 + scenario.revenue_change)
    for w in weeks:
        for cohort, share in MIX.items():
            invoices.append(dict(id=f"NEW-{w.date()}-{cohort}", cohort=cohort,
                                 due=w + pd.Timedelta(days=s["sales_terms_days"]),
                                 amount=weekly_sales * share, issued=w))
    events = []
    for inv in invoices:
        for lag, weight in COHORTS[inv["cohort"]]:
            date = max(start, inv["due"] + pd.Timedelta(days=lag)) + pd.Timedelta(days=scenario.dso_days)
            events.append(dict(invoice=inv["id"], cohort=inv["cohort"], date=date,
                               amount=inv["amount"] * weight))
    ledger = pd.DataFrame(events)
    cash, revolver, term = s["opening_cash"], s["opening_revolver"], s["opening_term_debt"]
    rows = []
    ebitda = s["ltm_ebitda"] + s["annual_revenue"] * scenario.revenue_change * s["gross_margin"]
    if ebitda <= 0:
        raise ValueError("scenario EBITDA must be positive to calculate leverage; review downside assumptions")
    for w in weeks:
        end = w + pd.Timedelta(days=7)

        def scheduled(name, column="amount", delay=0):
            df = t[name]
            dates = df["due_date"].clip(lower=start) if name == "ap" else df["date"]
            dates = dates + pd.Timedelta(weeks=delay)
            return float(df.loc[(dates >= w) & (dates < end), column].sum())

        receipt = float(ledger.loc[(ledger.date >= w) & (ledger.date < end), "amount"].sum())
        # Purchases generated after the snapshot are paid on net-30 terms; AP covers prior purchases.
        purchases = sum(weekly_sales * (1-s["gross_margin"]) for issue in weeks
                        if w <= issue + pd.Timedelta(days=30) < end)
        vendor = scheduled("ap") + purchases
        payroll, principal, interest = scheduled("payroll"), scheduled("debt", "principal"), scheduled("debt", "interest")
        interest += revolver * s["revolver_rate"] / 52
        capex = scheduled("capex", delay=scenario.capex_delay_weeks)
        term -= principal
        # Recompute ending eligible AR from invoice-level residuals, not a fixed facility proxy.
        collected = ledger.loc[ledger.date < end].groupby("invoice").amount.sum()
        eligible = 0.0
        total_ar = 0.0
        for inv in invoices:
            if inv["issued"] >= end:
                continue
            outstanding = max(0, inv["amount"] - collected.get(inv["id"], 0))
            total_ar += outstanding
            if inv["cohort"] != "watch" and (end - pd.Timedelta(days=1) - inv["due"]).days <= 90:
                eligible += outstanding
        capacity = max(0, min(s["facility_limit"], eligible*s["ar_advance"] +
                             s["eligible_inventory"]*s["inventory_advance"] - s["reserve"]))
        disbursements = vendor + payroll + principal + interest + capex + s["weekly_opex"]
        pre = cash + receipt - disbursements
        draw = min(max(0, s["minimum_cash"]-pre), max(0, capacity-revolver))
        # Cash sweep also cures an overadvance if cash exceeds the minimum cash target.
        repayment = min(revolver, max(0, pre-s["minimum_cash"]))
        ending = pre + draw - repayment
        revolver += draw - repayment
        available = max(0, capacity-revolver)
        net_debt = term + revolver - max(0, ending)
        row = dict(week=w, opening_cash=cash, receipts=receipt, vendors=vendor, payroll=payroll,
                   opex=s["weekly_opex"], principal=principal, interest=interest, capex=capex,
                   disbursements=disbursements, pre_financing=pre, draw=draw, repayment=repayment,
                   ending_cash=ending, revolver=revolver, term_debt=term, total_ar=total_ar,
                   eligible_ar=eligible, capacity=capacity, availability=available,
                   liquidity=ending+available, liquidity_headroom=ending+available-s["minimum_liquidity"],
                   leverage=net_debt/ebitda if ebitda > 0 else np.nan,
                   leverage_headroom=s["max_leverage"]*ebitda-net_debt,
                   overadvance=max(0, revolver-capacity), funding_gap=max(0, s["minimum_cash"]-ending))
        rows.append(row)
        cash = ending
    return Forecast(pd.DataFrame(rows), ledger, inputs, scenario)


def roll_forward(prior, refreshed, actuals, scenario=Scenario()):
    """Close exactly one week, preserve the prior forecast, rebase a fresh 13-week snapshot."""
    cols = ["week", "receipts", "disbursements", "draw", "repayment", "ending_cash", "term_debt"]
    required = set(cols) | {"opening_cash", "revolver"}
    if len(prior) != 13 or not required.issubset(prior.columns) or len(actuals) != 1:
        raise ValueError("roll-forward needs a 13-week prior forecast and exactly one actual week")
    numeric = prior[list(required - {"week"})].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(numeric.values).all():
        raise ValueError("prior forecast contains nonfinite balances")
    actual = actuals.copy()
    if not set(cols).issubset(actual.columns):
        raise ValueError(f"actuals require {', '.join(cols)}")
    dates = pd.to_datetime(prior.week)
    if not dates.reset_index(drop=True).equals(pd.Series(pd.date_range(dates.iloc[0], periods=13, freq="7D"))):
        raise ValueError("prior forecast must have 13 consecutive weekly dates")
    if pd.Timestamp(actual.iloc[0].week) != dates.iloc[0]:
        raise ValueError("actual week must match the first prior forecast week")
    if refreshed.settings["start_date"] != dates.iloc[0]+pd.Timedelta(days=7):
        raise ValueError("refreshed snapshot must start exactly one week later")
    for col in cols[1:]:
        actual[col] = pd.to_numeric(actual[col], errors="raise")
        if not np.isfinite(actual[col]).all() or (col != "ending_cash" and (actual[col] < 0).any()):
            raise ValueError("actuals must contain finite, nonnegative flows and debt")
    a, p = actual.iloc[0], prior.iloc[0]
    closing = p.opening_cash+a.receipts-a.disbursements+a.draw-a.repayment
    if abs(closing-a.ending_cash) > .01:
        raise ValueError("actual cash bridge does not reconcile")
    closing_rev = p.revolver-p.draw+p.repayment+a.draw-a.repayment
    if closing_rev < 0 or closing_rev > refreshed.settings["facility_limit"]:
        raise ValueError("actual revolver is outside facility bounds")
    # Explicit source-to-close controls prevent silently overriding a stale snapshot.
    for key, value in [("opening_cash", a.ending_cash), ("opening_revolver", closing_rev),
                       ("opening_term_debt", a.term_debt)]:
        if abs(refreshed.settings[key]-value) > .01:
            raise ValueError(f"refreshed {key} must match actual closing balance")
    variance = pd.DataFrame([dict(metric=col, forecast=float(p[col]), actual=float(a[col]),
                                 favorable_variance=float((p[col]-a[col]) if col in
                                                          ("disbursements", "draw") else (a[col]-p[col])))
                             for col in ["receipts", "disbursements", "ending_cash"]])
    result = forecast(refreshed, scenario)
    overlap = result.weeks.iloc[:12][["week", "ending_cash"]].merge(
        prior.iloc[1:][["week", "ending_cash"]].assign(week=lambda d: pd.to_datetime(d.week)),
        on="week", suffixes=("_current", "_prior"))
    overlap["change"] = overlap.ending_cash_current-overlap.ending_cash_prior
    return result, variance, overlap
