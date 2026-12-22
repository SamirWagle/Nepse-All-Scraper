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
    assert df.dtypes.apply(lambda d: d == object).all(), "columns should stay raw strings, not be cast to numeric"
    assert df.iloc[0]["amount"] == "1,000.00"


def test_save_floorsheet_noop_on_empty_records(tmp_path, monkeypatch):
    monkeypatch.setattr(rga, "FLOORSHEET_DIR", tmp_path)
    rga.save_floorsheet([], target_date=datetime.date(2099, 1, 1))
    assert list(tmp_path.iterdir()) == []
