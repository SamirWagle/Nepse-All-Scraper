"""Collect authorized market feeds in a private directory, separate from public exports."""
import argparse
import csv
import json
import math
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.parquet as pq
import requests

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "local-history" / "feeds"
NPT = ZoneInfo("Asia/Kathmandu")
CHUKUL = "https://chukul.com/api/data/historydata/"
NYT = "https://api.nepalytix.com/api/"


def bounds(day):
    start = int(datetime.combine(day, datetime.min.time(), NPT).timestamp())
    return start, start + 86399


def candle(o, h, low, c, v):
    if not (all(math.isfinite(x) for x in (o, h, low, c, v))
            and 0 < low <= min(o, c) <= max(o, c) <= h and v >= 0):
        raise ValueError("Invalid OHLCV")


def intraday(data, symbol, day, minutes):
    if not isinstance(data, dict) or data.get("s") != "ok" or not data.get("t"):
        raise ValueError("No intraday data")
    start, end = bounds(day)
    previous = start - 1
    bars = []
    for t, o, h, low, c, v in zip(*(data[key] for key in "tohlcv"), strict=True):
        if not isinstance(t, int) or not previous < t <= end or (t - start) % (minutes * 60):
            raise ValueError("Unexpected timestamp or ordering")
        candle(o, h, low, c, v)
        bars.append(dict(symbol=symbol, minutes=minutes, time=t, open=o, high=h, low=low,
                         close=c, turnover_npr=v if symbol == "NEPSE" else None,
                         volume=v if symbol != "NEPSE" else None))
        previous = t
    return bars


def daily(data, symbol, start, end):
    seen = set()
    rows = []
    rejected = 0
    for bar in data:
        day = date.fromisoformat(bar["date"])
        if bar["symbol"] != symbol or day in seen:
            raise ValueError("Mismatched symbol or duplicate date")
        if not start <= day <= end:
            continue
        seen.add(day)
        o, h, low, c, v = (float(bar[k]) for k in ("open", "high", "low", "close", "volume"))
        amount = bar.get("amount")
        try:
            candle(o, h, low, c, v)
        except ValueError:
            rejected += 1
            continue
        if amount is not None and (not math.isfinite(amount) or amount < 0):
            raise ValueError("Invalid turnover")
        rows.append(dict(date=day.isoformat(), symbol=symbol, open=o, high=h, low=low,
                         close=c, provider_volume=v, turnover_npr=amount, flat_review=o == h == low == c))
    if not rows:
        raise ValueError("No valid daily records")
    if rejected:
        print(symbol, "excluded invalid daily bars:", rejected)
    return rows


def snapshot_day(kind, data, symbol):
    if kind == "indices":
        stamp = data["live_data_timestamp"]
        if not data["data"] or data["count"] != len(data["data"]):
            raise ValueError("Incomplete index snapshot")
        for row in data["data"]:
            if not row["indices_name"] or not math.isfinite(row["latest_value"]):
                raise ValueError("Invalid index")
    elif kind == "details":
        stamp = data["latest_date"]
        if data["data"]["total_transactions"] < 0:
            raise ValueError("Invalid summary")
    else:
        if data["filters"]["symbol"] != symbol:
            raise ValueError("Unexpected floorsheet symbol")
        stamp = data["latest_date"]
        if data["summary"]["total_transactions"] < 0:
            raise ValueError("Invalid transaction count")
    return datetime.fromisoformat(stamp).date().isoformat()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        if path.suffix == ".parquet":
            pq.write_table(pa.Table.from_pylist(data), temp, compression="zstd")
        else:
            temp.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")))
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def collect(sources, symbols, start, end, minutes, snapshots, get):
    failures = []

    def run(label, task):
        try:
            task()
        except (ValueError, KeyError, TypeError, OSError) as exc:
            print("FAILED", label, exc)
            failures.append(label)

    def history(symbol):
        path = OUTPUT / "chukul" / f"{symbol}.parquet"
        data = get(CHUKUL, symbol=symbol, **{"from": bounds(start)[0], "to": bounds(end)[1]})
        rows = daily(data, symbol, start, end)
        merged = {r["date"]: r for r in pq.ParquetFile(path).read().to_pylist()} if path.exists() else {}
        merged.update((r["date"], r) for r in rows)
        save(path, [merged[k] for k in sorted(merged)])

    nyt = OUTPUT / "nepalytix"

    def bars(symbol, day):
        lo, hi = bounds(day)
        data = get(NYT + "intraday/ohlcv/", symbol=symbol, resolution=minutes, **{"from": lo, "to": hi})
        rows = intraday(data, symbol, day, minutes)
        path = nyt / f"{minutes}m" / str(day) / f"{symbol}.parquet"
        if path.exists():
            old = pq.ParquetFile(path).read(columns=["time"]).column("time").to_pylist()
            if not set(old).issubset(data["t"]):
                raise ValueError("Refusing to lose saved timestamps")
        save(path, rows)

    def snapshot(kind, endpoint, symbol=None):
        data = get(NYT + "live-market/" + endpoint, **({"symbol": symbol} if symbol else {}))
        day = snapshot_day(kind, data, symbol)
        save(nyt / "snapshots" / day / f"{symbol or kind}.json", data)

    def amounts(symbol):
        data = get(NYT + "live-market/floorsheet/amount-over-time/", symbol=symbol, interval="minute")
        if data["filters"]["symbol"] != symbol or data["filters"]["interval"] != "minute":
            raise ValueError("Unexpected amount series")
        dates = {datetime.fromisoformat(row["bucket"]).date() for row in data["data"] if row["bucket"]}
        if len(dates) != 1 or len(data["data"]) != data["count"]:
            raise ValueError("Ambiguous amount series date or count")
        # Preserve untimed trades without assigning them to a fabricated minute.
        save(nyt / "amounts" / str(dates.pop()) / f"{symbol}.json", data)

    if "chukul" in sources:
        for symbol in symbols:
            run(f"daily {symbol}", lambda: history(symbol))
    if "nepalytix" in sources:
        if snapshots:
            run("indices", lambda: snapshot("indices", "indices/"))
            run("market summary", lambda: snapshot("details", "floorsheet/details/"))
        for symbol in symbols:
            day = start
            while day <= end:
                run(f"{symbol} {day}", lambda: bars(symbol, day))
                day += timedelta(days=1)
            if snapshots and symbol != "NEPSE":
                run(f"summary {symbol}", lambda: snapshot("summary", "floorsheet/", symbol))
                run(f"amounts {symbol}", lambda: amounts(symbol))
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", action="append", choices=["chukul", "nepalytix"], required=True)
    parser.add_argument("--symbols", nargs="+", default=["NEPSE"])
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--minutes", type=int, choices=[1, 5, 15, 60], default=1)
    args = parser.parse_args()
    if any(not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]*", s) for s in args.symbols):
        parser.error("Use uppercase ticker symbols")
    with (ROOT / "data/indices/nepse.csv").open() as f:
        latest = max(date.fromisoformat(r["date"]) for r in csv.DictReader(f))
    end = args.end or latest
    start = args.start or end
    if start > end or end > datetime.now(NPT).date():
        parser.error("Invalid date range")
    with requests.Session() as session:
        blocked = set()

        def get(url, **params):
            host = url.split("/")[2]
            if host in blocked:
                raise ValueError("Provider paused after access or rate-limit response")
            time.sleep(1)
            response = session.get(url, params=params, timeout=20, allow_redirects=False)
            if response.status_code in (401, 403, 429):
                blocked.add(host)
            response.raise_for_status()
            if response.status_code != 200:
                raise ValueError("Unexpected HTTP status")
            return response.json()

        failures = collect(args.source, list(dict.fromkeys(args.symbols)), start, end,
                           args.minutes, not (args.start or args.end), get)
    if failures:
        raise SystemExit(f"{len(failures)} request(s) failed. Other successful files retained.")
    print("Saved private market data to", OUTPUT)


if __name__ == "__main__":
    main()
