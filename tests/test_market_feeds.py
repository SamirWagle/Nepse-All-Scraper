from datetime import date
import json

import pyarrow.parquet as pq
import pytest

import market_feeds as feeds


DAY = date(2027, 1, 1)
START = feeds.bounds(DAY)[0] + 11 * 3600
BARS = dict(s="ok", t=[START, START+60], o=[1, 2], h=[2, 3], l=[1, 2], c=[2, 3], v=[3, 4])
DAILY = dict(date=str(DAY), symbol="NEPSE", open=1, high=3, low=1, close=2, volume=23, amount=50)


@pytest.mark.parametrize("change", [
    dict(t=[START, START]), dict(t=[START, START-60]), dict(t=[START, START+86400]),
    dict(v=[1]), dict(v=[0, -1]), dict(s="no_data"), dict(h=[1, 1]), dict(c=[2, float("nan")]),
])
def test_reject_bad_bars(change):
    with pytest.raises(ValueError):
        feeds.intraday({**BARS, **change}, "NEPSE", DAY, 1)


def test_daily_validation_and_flat_flag():
    flat = dict(DAILY, date="2026-12-31", high=1, close=1)
    bad = dict(DAILY, date="2026-12-30", low=4)
    rows = feeds.daily([DAILY, flat, bad], "NEPSE", date(2026, 12, 30), DAY)
    assert [r["flat_review"] for r in rows] == [False, True]
    with pytest.raises(ValueError):
        feeds.daily([DAILY, DAILY], "NEPSE", DAY, DAY)


def test_repeat_and_partial_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(feeds, "OUTPUT", tmp_path)
    def get(url, **params):
        if url == feeds.CHUKUL:
            return [DAILY]
        assert params["from"] == START - 11*3600
        return BARS
    for _ in range(2):
        assert not feeds.collect(["chukul", "nepalytix"], ["NEPSE"], DAY, DAY, 1, False, get)
    path = tmp_path / "nepalytix/1m/2027-01-01/NEPSE.parquet"
    assert pq.read_table(path)["turnover_npr"].to_pylist() == [3, 4]
    assert pq.read_table(tmp_path / "chukul/NEPSE.parquet").num_rows == 1
    shorter = {k: v[:1] if isinstance(v, list) else v for k,v in BARS.items()}
    assert feeds.collect(["nepalytix"], ["NEPSE"], DAY, DAY, 1, False, lambda *a, **k: shorter)
    assert pq.read_table(path).num_rows == 2


def test_snapshots_keep_untimed_trades(tmp_path, monkeypatch):
    monkeypatch.setattr(feeds, "OUTPUT", tmp_path)
    def get(url, **params):
        if url.endswith("indices/"):
            return {"live_data_timestamp": str(DAY), "data": [{"indices_name":"NEPSE","latest_value":2}], "count":1}
        if url.endswith("details/"):
            return {"latest_date":str(DAY),"data":{"total_transactions":1}}
        if url.endswith("floorsheet/"):
            return {"filters":params,"latest_date":str(DAY),"summary":{"total_transactions":1}}
        if url.endswith("amount-over-time/"):
            return {"filters":params, "count":2,"data":[{"bucket":str(DAY)}, {"bucket":None}]}
        return BARS
    assert not feeds.collect(["nepalytix"], ["BBC"], DAY, DAY, 1, True, get)
    assert len(list(tmp_path.rglob("*.json"))) == 4
    assert json.loads((tmp_path / "nepalytix/amounts/2027-01-01/BBC.json").read_text())["data"][1]["bucket"] is None
    assert pq.read_table(tmp_path / "nepalytix/1m/2027-01-01/BBC.parquet")["volume"].to_pylist() == [3, 4]
