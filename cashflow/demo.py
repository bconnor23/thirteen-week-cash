"""Deterministic fictional company. Not derived from any client or private source."""
from pathlib import Path

import pandas as pd

from cashflow.inputs import DEFAULTS, validate


def synthetic():
    start = pd.Timestamp(DEFAULTS["start_date"])
    ar = []
    for i in range(90):
        cohort = ["core", "slow", "watch"][i % 3]
        ar.append([f"AR-{i+1:04}", f"Customer {i % 24 + 1:02}", cohort,
                   (start + pd.Timedelta(days=(i % 14) * 5 - 35)).date().isoformat(),
                   65_000 + (i % 9) * 12_500])
    tables = {
        "ar": pd.DataFrame(ar, columns=["id", "customer", "cohort", "due_date", "amount"]),
        "ap": pd.DataFrame([[f"AP-{i+1:04}", f"Vendor {i % 16 + 1:02}",
                             (start + pd.Timedelta(days=(i % 12) * 4 - 8)).date().isoformat(),
                             60_000 + (i % 7) * 10_000] for i in range(70)],
                           columns=["id", "vendor", "due_date", "amount"]),
        "payroll": pd.DataFrame([[f"PAY-{i+1}", (start + pd.Timedelta(days=11+14*i)).date().isoformat(),
                                  270_000] for i in range(6)], columns=["id", "date", "amount"]),
        "debt": pd.DataFrame([[f"DEBT-{i+1}", (start + pd.Timedelta(days=25+28*i)).date().isoformat(),
                               150_000, 115_000] for i in range(3)],
                             columns=["id", "date", "principal", "interest"]),
        "capex": pd.DataFrame([["CAP-1", "2027-02-15", 1_200_000]], columns=["id", "date", "amount"]),
        "settings": pd.DataFrame(DEFAULTS.items(), columns=["key", "value"]),
    }
    return validate(tables)


def write_demo(directory):
    path = Path(directory)
    path.mkdir(parents=True, exist_ok=True)
    data = synthetic()
    for name, table in data.tables.items():
        table.to_csv(path / f"{name}.csv", index=False, date_format="%Y-%m-%d")
    return data
