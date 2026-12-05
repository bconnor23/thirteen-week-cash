"""Streamlit interface. Run locally with: streamlit run app.py."""
import pandas as pd
import streamlit as st

from cashflow.demo import synthetic
from cashflow.inputs import load_uploads
from cashflow.model import Scenario, forecast, roll_forward
from cashflow.workbook import export

st.set_page_config(page_title="Thirteen | Cash visibility", page_icon="◒", layout="wide")
st.markdown("""<style>
 .block-container {padding-top:2rem;max-width:1500px;}
 h1 {letter-spacing:-1.7px;font-weight:700!important;}
 [data-testid="stMetric"] {background:white;border:1px solid #dce4eb;border-radius:10px;padding:20px;}
 [data-testid="stMetricValue"] {font-variant-numeric:tabular-nums;}
 [data-testid="stSidebar"] {border-right:1px solid #dce4eb;}
 .eyebrow {font-size:12px;letter-spacing:2px;color:#007f78;font-weight:700;}
 </style>""", unsafe_allow_html=True)
st.markdown('<div class="eyebrow">BRENDAN CONNOR / FINANCE SYSTEMS</div>', unsafe_allow_html=True)
st.title("Thirteen weeks. Clearer cash decisions.")
st.caption("Northstar Distribution · Fictional $80M distributor · Synthetic portfolio demonstration")

with st.sidebar:
    st.markdown("## THIRTEEN")
    st.caption("Cash visibility for the operating team")
    st.markdown("### Scenario controls")
    dso = st.toggle("DSO +10 days")
    downside = st.toggle("Revenue −15%")
    capex = st.toggle("Delay capex four weeks")
    st.divider()
    st.markdown("### Source package")
    uploads = st.file_uploader("One XLSX or all six CSVs", type=["csv", "xlsx"], accept_multiple_files=True)
    st.caption("Tables: ar, ap, payroll, debt, capex, settings. Without uploads, synthetic data are used.")
    st.markdown("### Weekly close (optional)")
    prior = st.file_uploader("Prior Forecast.csv", type="csv")
    actuals = st.file_uploader("One-week Actuals.csv", type="csv")
    st.caption("Upload a refreshed source package starting one week later. Opening balances must match actual close.")

try:
    inputs = load_uploads(uploads) if uploads else synthetic()
    scenario = Scenario(10 if dso else 0, -.15 if downside else 0, 4 if capex else 0)
    variance = overlap = None
    if bool(prior) != bool(actuals):
        st.warning("Weekly close requires both prior forecast and actuals.")
        st.stop()
    if prior:
        result, variance, overlap = roll_forward(pd.read_csv(prior), inputs, pd.read_csv(actuals), scenario)
    else:
        result = forecast(inputs, scenario)
except (ValueError, OSError, KeyError) as exc:
    st.error(f"Source validation failed: {exc}")
    st.stop()

df = result.weeks
st.markdown(f"**{scenario.label}** · Week of {df.week.min():%d %b %Y} to {df.week.max()+pd.Timedelta(days=6):%d %b %Y}")
metrics = st.columns(4)
for col, caption, value in zip(metrics,
                             ["Minimum cash", "Minimum liquidity", "Peak revolver", "Tightest leverage headroom"],
                             [df.ending_cash.min(), df.liquidity.min(), df.revolver.max(), df.leverage_headroom.min()]):
    col.metric(caption, f"${value / 1e6:,.2f}M" if value >= 0 else f"(${abs(value) / 1e6:,.2f}M)")
issues = []
if df.funding_gap.max() > .01:
    issues.append(f"Minimum cash shortfall peaks at ${df.funding_gap.max():,.0f}")
if df.overadvance.max() > .01:
    issues.append(f"Overadvance peaks at ${df.overadvance.max():,.0f}")
if (df.liquidity_headroom < 0).any() or (df.leverage_headroom < 0).any():
    issues.append("An illustrative covenant threshold is breached")
if issues:
    st.warning(" · ".join(issues))
else:
    st.success("Cash target and illustrative covenant thresholds are maintained throughout the forecast.")

cash, credit, close, method = st.tabs(["Cash outlook", "Credit & covenants", "Weekly close", "Method & sources"])
with cash:
    left, right = st.columns([2, 1])
    with left:
        st.subheader("Liquidity through the quarter")
        st.caption("USD millions · cash plus undrawn availability")
        st.line_chart(df.set_index("week")[["ending_cash", "liquidity"]].rename(
            columns={"ending_cash": "Ending cash", "liquidity": "Total liquidity"}) / 1e6,
            color=["#007F78", "#13263C"], height=300)
    with right:
        st.subheader("Receipts & disbursements")
        st.caption("USD millions · timing matters as much as totals")
        st.bar_chart(df.set_index("week")[["receipts", "disbursements"]].rename(
            columns={"receipts": "Receipts", "disbursements": "Disbursements"}) / 1e6,
            color=["#007F78", "#B1BFCE"], height=300)
    st.subheader("The weekly cash bridge")
    display = df[["week", "opening_cash", "receipts", "disbursements", "draw", "repayment", "ending_cash"]].copy()
    display["week"] = display.week.dt.strftime("%d %b")
    display = display.set_index("week").T / 1000
    display.index = ["Opening cash", "Receipts", "Disbursements", "Revolver draw", "Revolver repayment", "Ending cash"]
    st.caption("USD thousands · negatives in parentheses")
    st.dataframe(display.style.format(lambda x: f"({abs(x):,.1f})" if x < 0 else f"{x:,.1f}"),
                 use_container_width=True)
with credit:
    st.subheader("Borrowing base and covenant headroom")
    st.caption("Illustrative weekly tests; actual credit agreements may define these measures differently.")
    st.line_chart(df.set_index("week")[["capacity", "revolver", "availability"]] / 1e6, height=300)
    st.dataframe(df[["week", "eligible_ar", "capacity", "availability", "liquidity_headroom", "leverage",
                     "leverage_headroom", "overadvance", "funding_gap"]], hide_index=True, use_container_width=True)
with close:
    if variance is None:
        st.info("Run the included weekly-close example or upload prior forecast, actuals and refreshed inputs.")
        st.code("cashflow --input 'examples/Next Week' --prior examples/Forecast.csv "
                "--actuals examples/Actuals.csv --output 'outputs/Weekly Close'")
    else:
        st.subheader("Closed-week variance")
        st.caption("Positive = favorable. Actual ending cash becomes the refreshed opening balance.")
        st.dataframe(variance, hide_index=True, use_container_width=True)
        st.subheader("Twelve overlapping weeks")
        st.dataframe(overlap, hide_index=True, use_container_width=True)
with method:
    st.markdown("""**Collection curves.** Core: 80% due / 20% +7 days. Slow: 40% due / 40% +14 / 20% +28.
    Watch: 20% due / 40% +21 / 30% +49; 10% remains uncollected. Watch AR is ineligible.

    **Borrowing base.** 85% eligible AR + 50% eligible inventory, less reserves, capped at facility limit.
    AR over 90 days past due is excluded. Excess cash repays debt; constrained draws surface shortfalls.

    **Covenants.** Liquidity = cash + availability. Net leverage = net debt / scenario EBITDA.
    Revenue downside reduces pro forma EBITDA by lost revenue × gross margin; this is an illustrative proxy.

    **Scope.** New sales and purchases use net-30 terms. Weekly sales are annual revenue / 52.
    Payroll, term debt and capex use supplied calendars. Inventory stays constant. No daily cash timing,
    tax, seasonality or legal covenant interpretation. Exports contain frozen engine schedules and live summary
    formulas; change assumptions here and regenerate. No AI inference or external service is required.
    """)
    for name, table in inputs.tables.items():
        with st.expander(name.upper()):
            st.dataframe(table, hide_index=True)

st.divider()
buttons = st.columns([1, 1, 2])
buttons[0].download_button("Download lender workbook", export(result, variance, overlap), "Cash Forecast.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
buttons[1].download_button("Save forecast for next week", df.to_csv(index=False, date_format="%Y-%m-%d"),
                           "Forecast.csv", "text/csv")
buttons[2].caption("Local processing · No API keys · Synthetic examples only · MIT licensed")
