import datetime

import pandas as pd

import run_github_actions as rga


def test_save_floorsheet_writes_parquet_with_string_columns(tmp_path, monkeypatch):
    monkeypatch.setattr(rga, "FLOORSHEET_DIR", tmp_path)

    records = [
        {"date": "2099-01-01", "sn": "1", "contract_no": "c1", "stock_symbol": "ADBL",
         "buyer": "1", "seller": "2", "quantity": "100", "rate": "10.00", "amount": "1,000.00"},
        {"date": "2099-01-01", "sn": "2", "contract_no": "c2", "stock_symbol": "NABIL",
         "buyer": "3", "seller": "4", "quantity": "200", "rate": "20.00", "amount": "4,000.00"},
    ]
    rga.save_floorsheet(records, target_date=datetime.date(2099, 1, 1))

    out_path = tmp_path / "floorsheet_2099-01-01.parquet"
    assert out_path.exists()

    df = pd.read_parquet(out_path)
    assert list(df.columns) == rga.FLOORSHEET_FIELDS
    assert len(df) == 2
    # Values must round-trip exactly as given — commas and all — not get
    # parsed/cast into numbers. Check content, not the dtype's label: pandas'
    # string dtype implementation (object vs "str" vs "string[pyarrow]") is a
    # version-dependent internal detail, not something a consumer should care
    # about, so asserting on it here would make this test pandas-version-brittle.
    assert not any(pd.api.types.is_numeric_dtype(df[col]) for col in df.columns)
    assert df.iloc[0]["amount"] == "1,000.00"
    assert df.iloc[1]["amount"] == "4,000.00"
    assert df.iloc[0]["quantity"] == "100"


def test_save_floorsheet_noop_on_empty_records(tmp_path, monkeypatch):
    monkeypatch.setattr(rga, "FLOORSHEET_DIR", tmp_path)
    rga.save_floorsheet([], target_date=datetime.date(2099, 1, 1))
    assert list(tmp_path.iterdir()) == []
