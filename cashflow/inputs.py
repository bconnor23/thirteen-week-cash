"""Strict, shared CSV/XLSX contracts. Amounts are USD, dates are ISO local dates."""
from dataclasses import dataclass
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


def validate(tables):
    """Fail before modeling: no silent coercion, missing keys or duplicate invoices."""
    clean = {}
    for name, columns in SCHEMAS.items():
        if name not in tables or not set(columns).issubset(tables[name].columns):
            raise ValueError(f"{name}: required columns are {', '.join(columns)}")
        df = tables[name][columns].copy()
        if df.isna().any().any():
            raise ValueError(f"{name}: blank values are not allowed")
        key = "key" if name == "settings" else "id"
        if df[key].astype(str).str.strip().eq("").any() or df[key].duplicated().any():
            raise ValueError(f"{name}: IDs/keys must be nonblank and unique")
        for col in ("date", "due_date"):
            if col in df:
                try:
                    df[col] = pd.to_datetime(df[col], format="%Y-%m-%d", errors="raise").dt.normalize()
                except (ValueError, TypeError) as exc:
                    raise ValueError(f"{name}: invalid ISO date") from exc
        for col in ("amount", "principal", "interest"):
            if col in df:
                try:
                    df[col] = pd.to_numeric(df[col], errors="raise").astype(float)
                except (ValueError, TypeError) as exc:
                    raise ValueError(f"{name}: {col} must be numeric") from exc
                if not np.isfinite(df[col]).all() or (df[col] < 0).any():
                    raise ValueError(f"{name}: {col} must be finite and nonnegative")
        clean[name] = df
    raw = dict(zip(clean["settings"].key, clean["settings"].value))
    if set(raw) != set(DEFAULTS):
        raise ValueError("settings: keys must exactly match the documented template")
    try:
        settings = {k: (pd.Timestamp(v).normalize() if k == "start_date" else float(v))
                    for k, v in raw.items()}
    except (TypeError, ValueError) as exc:
        raise ValueError("settings: invalid value") from exc
    if pd.isna(settings["start_date"]) or settings["start_date"].dayofweek != 0:
        raise ValueError("start_date must be a Monday")
    for k, v in settings.items():
        if k != "start_date" and (not np.isfinite(v) or v < 0):
            raise ValueError(f"settings: {k} must be finite and nonnegative")
    for k in ("ar_advance", "inventory_advance", "gross_margin"):
        if settings[k] > 1:
            raise ValueError(f"settings: {k} must be between 0 and 1")
    if settings["ltm_ebitda"] <= 0 or settings["sales_terms_days"] % 1:
        raise ValueError("EBITDA must be positive and sales terms must be whole days")
    if settings["opening_revolver"] > settings["facility_limit"]:
        raise ValueError("opening revolver exceeds facility limit")
    if not set(clean["ar"].cohort).issubset(COHORTS):
        raise ValueError("ar: cohort must be core, slow or watch")
    for name in ("payroll", "debt", "capex"):
        if (clean[name].date < settings["start_date"]).any():
            raise ValueError(f"{name}: scheduled dates precede snapshot start")
    if clean["debt"].principal.sum() > settings["opening_term_debt"]:
        raise ValueError("scheduled principal exceeds opening term debt")
    clean["settings"] = pd.DataFrame([(k, v.date().isoformat() if k == "start_date" else v)
                                      for k, v in settings.items()], columns=["key", "value"])
    return Inputs(clean, settings)


def load(source):
    """Read a directory of named CSVs or an XLSX with six matching sheet names."""
    if isinstance(source, (str, Path)) and Path(source).is_dir():
        return validate({name: pd.read_csv(Path(source) / f"{name}.csv") for name in SCHEMAS})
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
        tables[name] = pd.read_csv(file)
    return validate(tables)
