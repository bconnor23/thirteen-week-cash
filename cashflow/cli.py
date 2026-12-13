"""Local-only batch interface; no credentials, networking, or data persistence services."""
import argparse
import warnings
from pathlib import Path

import pandas as pd

from cashflow.demo import write_demo
from cashflow.inputs import InputError, load
from cashflow.model import Scenario, forecast, roll_forward
from cashflow.workbook import export


def controls(inputs):
    """Report source totals before timing assumptions or scenario changes."""
    start = inputs.settings["start_date"]
    end = start + pd.Timedelta(days=90)
    yield f"Checks passed | {start.date()} through {end.date()} | USD"
    yield f"settings: {len(inputs.settings)} keys | opening cash {inputs.settings['opening_cash']:,.2f}"
    for name in ("ar", "ap", "payroll", "debt", "capex"):
        table = inputs.tables[name]
        dates = table["due_date" if name in ("ar", "ap") else "date"]
        span = f"{dates.min().date()} to {dates.max().date()}" if len(table) else "empty"
        fields = ("principal", "interest") if name == "debt" else ("amount",)
        totals = " | ".join(f"{field} {table[field].sum():,.2f}" for field in fields)
        yield (f"{name}: {len(table)} rows | {span} | {totals} | before {(dates < start).sum()}"
               f" | in window {dates.between(start, end).sum()} | after {(dates > end).sum()}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="13-week cash forecast (synthetic portfolio demo)")
    parser.add_argument("--check", action="store_true", help="validate sources and print controls only")
    parser.add_argument("--input", type=Path, default=Path("examples"), help="CSV directory or XLSX")
    parser.add_argument("--output", type=Path, default=Path("outputs"))
    parser.add_argument("--demo", action="store_true", help="write deterministic example CSVs before forecasting")
    parser.add_argument("--dso", action="store_true")
    parser.add_argument("--downside", action="store_true")
    parser.add_argument("--delay-capex", action="store_true")
    parser.add_argument("--prior", type=Path, help="previous Forecast.csv for one-week close")
    parser.add_argument("--actuals", type=Path, help="one closed week, CSV")
    args = parser.parse_args(argv)
    if args.check:
        if any((args.demo, args.dso, args.downside, args.delay_capex, args.prior, args.actuals)):
            parser.error("--check only accepts source inputs. Remove demo, scenario and close options.")
        try:
            with warnings.catch_warnings():
                # Never echo workbook metadata or silently pass parser warnings.
                warnings.simplefilter("error", UserWarning)
                warnings.simplefilter("error", pd.errors.ParserWarning)
                inputs = load(args.input)
        except InputError as exc:
            parser.exit(2, f"Input error: {exc}\n")
        except Exception:  # noqa: BLE001
            # Third-party workbook parsers can include source data in exception messages.
            parser.exit(2, "Cannot check input. Verify the CSV directory or readable XLSX template.\n")
        print("\n".join(controls(inputs)))
        return
    if bool(args.prior) != bool(args.actuals):
        parser.error("--prior and --actuals must be supplied together")
    try:
        inputs = write_demo(args.input) if args.demo else load(args.input)
        scenario = Scenario(10 if args.dso else 0, -.15 if args.downside else 0, 4 if args.delay_capex else 0)
        variance = overlap = None
        if args.prior:
            result, variance, overlap = roll_forward(pd.read_csv(args.prior), inputs,
                                                     pd.read_csv(args.actuals), scenario)
        else:
            result = forecast(inputs, scenario)
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "Cash Forecast.xlsx").write_bytes(export(result, variance, overlap))
        result.weeks.to_csv(args.output / "Forecast.csv", index=False, date_format="%Y-%m-%d")
        if variance is not None:
            variance.to_csv(args.output / "Variance.csv", index=False)
            overlap.to_csv(args.output / "Forecast Changes.csv", index=False, date_format="%Y-%m-%d")
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"Input error: {exc}\n")
    print(f"Generated 13 weeks: {args.output / 'Cash Forecast.xlsx'} ({scenario.label})")


if __name__ == "__main__":
    main()
