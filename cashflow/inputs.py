"""Strict, shared CSV/XLSX contracts. Amounts are USD, dates are ISO local dates."""
from dataclasses import dataclass
from datetime import date
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

SCHEMAS = {
    "ar": ["id", "customer", "cohort", "due_date", "amount"],
    "ap": ["id", "vendor", "due_date", "amount"],
    "payroll": ["id", "date", "amount"],
    "debt": ["id", "date", "principal", "interest"],
    "capex": ["id", "date", "amount"],
    "settings": ["key", "value"],
}
DEFAULTS = {
    "start_date": "2027-01-04", "opening_cash": 1_500_000, "opening_revolver": 3_000_000,
    "opening_term_debt": 18_000_000, "facility_limit": 10_000_000, "reserve": 500_000,
    "eligible_inventory": 4_000_000, "ar_advance": .85, "inventory_advance": .5,
    "minimum_cash": 1_000_000, "minimum_liquidity": 2_000_000, "max_leverage": 4.5,
    "ltm_ebitda": 6_500_000, "annual_revenue": 80_000_000, "gross_margin": .26,
    "weekly_opex": 130_000, "revolver_rate": .09, "sales_terms_days": 30,
}
COHORTS = {"core": ((0, .8), (7, .2)), "slow": ((0, .4), (14, .4), (28, .2)),
           "watch": ((0, .2), (21, .4), (49, .3))}
MIX = {"core": .65, "slow": .25, "watch": .10}


@dataclass
class Inputs:
    tables: dict
    settings: dict


class InputError(ValueError):
    """A correction safe to display without quoting uploaded cells or paths."""


def reject(name, field, mask, fix):
    rows = np.flatnonzero(mask)
    if rows.size:
        raise InputError(f"{name} row {rows[0] + 2}, {field}: {fix}")


def validate(tables):
    """Use spreadsheet row numbers, including the header, regardless of index labels."""
    clean = {}
    for name, columns in SCHEMAS.items():
        if name not in tables:
            raise InputError(f"{name}: add the missing table")
        missing = [col for col in columns if col not in tables[name]]
        if missing:
            raise InputError(f"{name}: add required columns {', '.join(missing)}")
        df = tables[name][columns].copy()
        for col in columns:
            reject(name, col, df[col].isna() | df[col].astype(str).str.strip().eq(""),
                   "fill in the blank cell")
        key = "key" if name == "settings" else "id"
        reject(name, key, df[key].astype(str).str.strip().duplicated(), "use a unique ID or key")
        for col in ("date", "due_date"):
            if col in df:
                dates = pd.to_datetime(df[col], format="%Y-%m-%d", errors="coerce")
                reject(name, col, dates.isna(), "use YYYY-MM-DD")
                df[col] = dates.dt.normalize()
        for col in ("amount", "principal", "interest"):
            if col in df:
                values = pd.to_numeric(df[col], errors="coerce").astype(float)
                reject(name, col, ~np.isfinite(values) | (values < 0), "enter a finite nonnegative number")
                df[col] = values
        clean[name] = df

    config = clean["settings"]
    missing = ", ".join(k for k in DEFAULTS if k not in set(config.key))
    fix = "keys must exactly match the template"
    if missing:
        fix += f" (missing {missing})"
    reject("settings", "key", ~config.key.isin(DEFAULTS), fix)
    if missing:
        raise InputError(f"settings: {fix}")

    settings = {}
    for row, (k, raw) in enumerate(config.itertuples(index=False, name=None), 2):
        location = f"settings row {row}, value ({k})"
        if k == "start_date":
            if isinstance(raw, date):
                value = pd.Timestamp(raw).normalize()
            else:
                value = pd.to_datetime(str(raw), format="%Y-%m-%d", errors="coerce")
            if pd.isna(value) or value.dayofweek != 0:
                raise InputError(f"{location}: enter a Monday in YYYY-MM-DD format")
        else:
            try:
                value = float(raw)
            except (TypeError, ValueError, OverflowError):
                raise InputError(f"{location}: enter a number") from None
            if not np.isfinite(value) or value < 0:
                raise InputError(f"{location}: enter a finite nonnegative number")
            if k in ("ar_advance", "inventory_advance", "gross_margin") and value > 1:
                raise InputError(f"{location}: enter a fraction between 0 and 1")
            if k == "ltm_ebitda" and value == 0:
                raise InputError(f"{location}: enter positive EBITDA")
            if k == "sales_terms_days" and value % 1:
                raise InputError(f"{location}: enter whole days")
        settings[k] = value

    if settings["opening_revolver"] > settings["facility_limit"]:
        reject("settings", "value", config.key.eq("opening_revolver"),
               "opening revolver exceeds facility limit")
    reject("ar", "cohort", ~clean["ar"].cohort.isin(COHORTS), "choose core, slow or watch")
    for name in ("payroll", "debt", "capex"):
        reject(name, "date", clean[name].date < settings["start_date"],
               "scheduled dates cannot precede snapshot start")
    reject("debt", "principal", clean["debt"].principal.cumsum() > settings["opening_term_debt"],
           "scheduled principal exceeds opening term debt")
    clean["settings"] = pd.DataFrame([(k, v.date().isoformat() if k == "start_date" else v)
                                      for k, v in settings.items()], columns=["key", "value"])
    return Inputs(clean, settings)


def read_csv(source, name):
    try:
        table = pd.read_csv(source, skip_blank_lines=False)
    except (OSError, ValueError):
        raise InputError(f"{name}.csv: check file, UTF-8 encoding, header and column count") from None
    # An extra delimiter in the first record can make pandas silently infer an index.
    if not isinstance(table.index, pd.RangeIndex):
        raise InputError(f"{name}.csv: check for extra fields or unquoted commas")
    return table


def load(source):
    """Read a directory of named CSVs or an XLSX with six matching sheet names."""
    if isinstance(source, (str, Path)) and Path(source).is_dir():
        return validate({name: read_csv(Path(source) / f"{name}.csv", name) for name in SCHEMAS})
    if isinstance(source, bytes):
        source = BytesIO(source)
    return validate(pd.read_excel(source, sheet_name=None, engine="openpyxl"))


def load_uploads(files):
    if len(files) == 1 and files[0].name.lower().endswith(".xlsx"):
        return load(files[0])
    tables = {}
    for file in files:
        name = Path(file.name).stem.lower()
        if name in tables:
            raise ValueError(f"duplicate uploaded table: {name}")
        file.seek(0)
        tables[name] = read_csv(file, name)
    return validate(tables)
