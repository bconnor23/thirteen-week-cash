"""Exercise the read-only interface using only synthetic data."""
from pathlib import Path
from shutil import copyfile

import pytest

from cashflow.cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture
def snapshot(tmp_path):
    for path in EXAMPLES.glob("*.csv"):
        copyfile(path, tmp_path / path.name)
    return tmp_path


def contents(folder):
    return {p.name: p.read_bytes() for p in folder.iterdir()}


def test_controls(snapshot, capsys, monkeypatch):
    monkeypatch.chdir(snapshot)
    before = contents(snapshot)
    main(["--check", "--input", "."])
    report = capsys.readouterr().out
    assert "2027-01-04 through 2027-04-04" in report
    assert "amount 10,350,000.00 | before 48 | in window 42 | after 0" in report
    assert "principal 450,000.00 | interest 345,000.00" in report
    main(["--check", "--input", str(EXAMPLES / "Inputs.xlsx")])
    assert report == capsys.readouterr().out
    assert contents(snapshot) == before


@pytest.mark.parametrize("name,data,location", [
    ("ap", "id,vendor,due_date,amount\na,SECRET,2027-01-01,1\nb,SECRET,2027-01-02,SECRET", "ap row 3, amount"),
    ("capex", "id,date,amount\na,NaT,1", "capex row 2, date"),
    ("payroll", "id,date,amount\na,2027-01-04,1\n a ,2027-01-05,2", "payroll row 3, id"),
    ("ar", "id,customer,cohort,due_date,amount\nx,   ,core,2027-01-04,5", "ar row 2, customer"),
    ("settings", "key,value\nSECRET,17", "settings row 2, key"),
    ("debt", "", "debt.csv"),
    ("ap", "id,vendor,due_date,amount\nSECRET,a,b,2027-01-04,20", "ap.csv"),
    ("ar", None, "ar.csv"),
    ("settings", (EXAMPLES / "settings.csv").read_text().replace("1500000.0", "SECRET"),
     "settings row 3, value (opening_cash)"),
])
def test_correction(snapshot, capsys, name, data, location):
    path = snapshot / f"{name}.csv"
    if data is None:
        path.unlink()
    else:
        path.write_text(data)
    before = contents(snapshot)
    with pytest.raises(SystemExit) as err:
        main(["--check", "--input", str(snapshot), "--output", str(snapshot / "unused")])
    result = capsys.readouterr()
    assert err.value.code == 2 and not result.out
    assert location in result.err
    assert "SECRET" not in result.err and str(snapshot) not in result.err
    assert contents(snapshot) == before


def test_unreadable_workbook_and_conflicts(tmp_path, capsys):
    path = tmp_path / "SECRET.xlsx"
    path.write_bytes(b"SECRET")
    for flags in ([], ["--demo"], ["--downside"], ["--prior", "x", "--actuals", "y"]):
        with pytest.raises(SystemExit) as err:
            main(["--check", "--input", str(path), *flags])
        assert err.value.code == 2
        assert "SECRET" not in capsys.readouterr().err
    assert contents(tmp_path) == {"SECRET.xlsx": b"SECRET"}


def test_empty_and_boundaries(snapshot, capsys):
    (snapshot / "capex.csv").write_text("id,date,amount\n")
    (snapshot / "payroll.csv").write_text("id,date,amount\na,2027-04-04,1\nb,2027-04-05,2")
    main(["--check", "--input", str(snapshot)])
    out = capsys.readouterr().out
    assert "capex: 0 rows | empty" in out
    assert "amount 3.00 | before 0 | in window 1 | after 1" in out
