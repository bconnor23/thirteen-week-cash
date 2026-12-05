"""Offline documentation preview. This is explicitly separate from the Streamlit runtime."""
from html import escape


def render(result):
    w = result.weeks

    def money(value):
        return f"({abs(value):,.1f})" if value < 0 else f"{value:,.1f}"

    cards = "".join(f'<div class="metric"><span>{caption}</span><strong>{money(value/1e6)}<small> M</small></strong></div>'
                    for caption, value in [("MINIMUM CASH", w.ending_cash.min()), ("MINIMUM LIQUIDITY", w.liquidity.min()),
                                            ("PEAK REVOLVER", w.revolver.max()),
                                            ("LEVERAGE HEADROOM", w.leverage_headroom.min())])
    high, low = max(w.liquidity.max(), 1e6)*1.08, min(0, w.ending_cash.min())-200_000

    def y(v):
        return 245-(v-low)/(high-low)*210

    lines = ""
    for field, color in [("liquidity", "#13263C"), ("ending_cash", "#007F78")]:
        points = " ".join(f"{65+i*66},{y(v):.2f}" for i, v in enumerate(w[field]))
        lines += f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3.5"/>'
        lines += "".join(f'<circle cx="{65+i*66}" cy="{y(v):.2f}" r="4" fill="{color}"/>'
                         for i, v in enumerate(w[field]))
    grid = "".join(f'<line x1="65" y1="{y(v):.2f}" x2="865" y2="{y(v):.2f}" stroke="#e5ebf0"/>'
                   f'<text x="45" y="{y(v)+4:.2f}" text-anchor="end">{v/1e6:.1f}</text>'
                   for v in [low+(high-low)*i/4 for i in range(5)])
    labels = "".join(f'<text x="{65+i*66}" y="275" text-anchor="middle">{date:%d %b}</text>'
                     for i, date in enumerate(w.week) if i % 2 == 0)
    graph = f'<svg viewBox="0 0 900 300">{grid}{lines}{labels}</svg>'
    headers = "".join(f"<th>{v:%d %b}</th>" for v in w.week)
    rows = ""
    for field, caption in [("opening_cash", "Opening cash"), ("receipts", "Receipts"),
                           ("disbursements", "Disbursements"), ("draw", "Revolver draws"),
                           ("repayment", "Revolver repayments"), ("ending_cash", "Ending cash"),
                           ("liquidity_headroom", "Liquidity headroom")]:
        cells = "".join(f'<td class="negative">({abs(v)/1000:,.1f})</td>' if v < 0 else
                        f'<td>{v/1000:,.1f}<span class="reserve">)</span></td>' for v in w[field])
        rows += f'<tr class="{"total" if field == "ending_cash" else ""}"><th>{caption}</th>{cells}</tr>'
    risk = w.funding_gap.max() > .01 or w.overadvance.max() > .01 or w.leverage_headroom.min() < 0 or w.liquidity_headroom.min() < 0
    status = (f'Action required: minimum cash shortfall ${w.funding_gap.max()/1e6:.2f}M · '
              f'tightest leverage headroom ${w.leverage_headroom.min()/1e6:.2f}M') if risk else (
              'Cash target and illustrative covenant thresholds maintained across all thirteen weeks.')
    toggles = "".join(f'<div class="toggle"><span>{caption}</span><b class="{"on" if active else ""}"></b></div>'
                      for caption, active in [("DSO +10 days", result.scenario.dso_days),
                                               ("Revenue −15%", result.scenario.revenue_change),
                                               ("Delay capex four weeks", result.scenario.capex_delay_weeks)])
    return f'''<!doctype html><html><head><meta charset="utf-8"><title>Thirteen cash outlook</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f5f7fa;color:#13263c;font:14px Arial,sans-serif}}
aside{{position:absolute;top:0;bottom:0;width:245px;background:white;border-right:1px solid #dce4eb;padding:38px 25px}}
.brand{{font-size:24px;font-weight:800;letter-spacing:3px}}aside p{{color:#637487;font-size:12px;line-height:1.6}}
aside h3{{margin-top:36px;font-size:14px}}.toggle{{display:flex;justify-content:space-between;align-items:center;margin:24px 0;font-size:12px}}
.toggle b{{width:31px;height:18px;border-radius:12px;background:#d2dce4;position:relative}}
.toggle b:after{{content:'';position:absolute;left:3px;top:3px;width:12px;height:12px;border-radius:50%;background:white}}
.toggle b.on{{background:#007f78}}.toggle b.on:after{{left:16px}}.tag{{margin-top:40px;border-top:1px solid #dce4eb;padding-top:20px}}
main{{margin-left:245px;padding:36px 42px}}.eyebrow{{color:#007f78;letter-spacing:2px;font-size:11px;font-weight:bold}}
h1{{font-size:36px;letter-spacing:-1.4px;margin:14px 0 10px}}.muted{{color:#66788b;font-size:12px}}
.period{{margin:24px 0 20px;font-size:13px}}.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}}
.metric{{background:white;border:1px solid #dce4eb;border-radius:10px;padding:20px}}.metric span{{font-size:10px;letter-spacing:1px;color:#627488}}
.metric strong{{display:block;font-size:30px;margin-top:12px;font-variant-numeric:tabular-nums}}small{{font-size:18px;color:#637487}}
.status{{padding:13px 17px;background:{'#fff1df' if risk else '#e6f3ed'};border-radius:7px;margin:20px 0;font-size:12px}}
.tabs{{display:flex;gap:34px;border-bottom:1px solid #dce4eb;margin:24px 0}}.tabs span{{padding-bottom:14px;color:#637487;font-size:13px}}
.tabs span:first-child{{color:#007f78;border-bottom:3px solid #007f78;font-weight:bold}}
.chart{{background:white;border:1px solid #dce4eb;border-radius:10px;padding:22px}}h2{{font-size:18px;margin:0 0 8px}}
.chart svg{{height:260px;width:100%;margin-top:8px}}svg text{{font:11px Arial;fill:#637487}}
.legend{{float:right;font-size:11px;margin-top:-36px}}.legend span{{margin-left:20px}}.dot{{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px}}
.bridge{{margin-top:24px}}table{{border-collapse:collapse;width:100%;font-size:10px;margin-top:14px;background:white;border-radius:7px;overflow:hidden}}
th,td{{padding:10px 7px;border-bottom:1px solid #e7edf2;white-space:nowrap}}th{{text-align:left;font-weight:400}}thead th{{background:#e8eff5;font-weight:bold}}
td{{text-align:right;font-variant-numeric:tabular-nums}}td.negative{{color:#b42318}}.reserve{{visibility:hidden}}tr.total{{background:#e8eff5;font-weight:bold}}
footer{{display:flex;align-items:center;justify-content:space-between;margin-top:24px;font-size:11px;color:#637487}}
.button{{background:#007f78;color:white;padding:12px 18px;border-radius:6px;font-weight:bold}}.note{{margin-top:16px;color:#637487;font-size:10px}}
</style></head><body><aside><div class="brand">THIRTEEN</div><p>Cash visibility for<br>the operating team</p><h3>Scenario controls</h3>{toggles}
<div class="tag"><h3>Source package</h3><p>AR / AP agings<br>Payroll calendar<br>Debt schedule / opening cash<br>Capex plan</p><p>CSV + XLSX supported</p></div>
<div class="tag"><p>FICTIONAL COMPANY<br>$80M annual revenue<br>100% synthetic data</p></div></aside><main>
<div class="eyebrow">BRENDAN CONNOR / FINANCE SYSTEMS</div><h1>Thirteen weeks. Clearer cash decisions.</h1>
<div class="muted">Northstar Distribution · Fictional $80M distributor · Synthetic portfolio demonstration</div>
<div class="period"><b>{escape(result.scenario.label)}</b> · Week of {w.week.min():%d %b %Y} to {w.week.max():%d %b %Y}</div>
<div class="cards">{cards}</div><div class="status">{escape(status)}</div><div class="tabs"><span>Cash outlook</span><span>Credit & covenants</span><span>Weekly close</span><span>Method & sources</span></div>
<div class="chart"><h2>Liquidity through the quarter</h2><div class="muted">USD millions · cash plus undrawn availability</div>
<div class="legend"><span><i class="dot" style="background:#007f78"></i>Ending cash</span><span><i class="dot" style="background:#13263c"></i>Total liquidity</span></div>{graph}</div>
<div class="bridge"><h2>The weekly cash bridge</h2><div class="muted">USD thousands · negatives in parentheses</div>
<table><thead><tr><th>Week commencing</th>{headers}</tr></thead><tbody>{rows}</tbody></table></div>
<footer><div class="button">Lender workbook export</div><span>Local processing · No API keys · MIT licensed</span></footer>
<div class="note">Static documentation preview generated from the live forecast engine; launch Streamlit for interactive controls and downloads.</div>
</main></body></html>'''
