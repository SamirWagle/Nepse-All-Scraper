"""Compare supplied NEPSE history with scraper closes. Keep results outside published data."""
import csv
import json
import math
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def compare(local, history):
    provider = {}
    for row in history:
        if row.get("symbol") != "NEPSE":
            continue
        day = date.fromisoformat(row["date"]).isoformat()
        if day in provider:
            raise ValueError(f"Duplicate NEPSE date {day}")
        provider[day] = row
    if not provider:
        raise ValueError("No NEPSE rows supplied")
    for day in sorted(local.keys() | provider.keys()):
        point = local.get(day, {})
        bar = provider.get(day)
        out = dict(date=day, current=point.get("current"), turnover=point.get("turnover"))
        if not bar:
            yield dict(out, status="scraper_only")
            continue
        o, h, low, c = [float(bar[k]) for k in ("open", "high", "low", "close")]
        if not (0 < low <= min(o, c) <= max(o, c) <= h and all(map(math.isfinite, (o, h, low, c)))):
            yield dict(out, status="invalid")
            continue
        if o == h == low == c:
            yield dict(out, status="flat_review", provider_close=c)
            continue
        status = "provider_only"
        if point:
            close = float(point["current"])
            status = "matched" if low <= close <= h and abs(close - c) <= 0.010001 else "conflict"
        yield dict(out, status=status, open=o, high=h, low=low, provider_close=c,
                   provider_volume=bar.get("volume"), provider_amount=bar.get("amount"))


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path, help="NEPSE daily JSON array or Nepsy's nepse-daily.json cache")
    args = parser.parse_args()
    rows = json.loads(args.history.read_text())
    if isinstance(rows, dict):
        rows = [dict(v, date=k, symbol="NEPSE", amount=v.get("turnover")) for k, v in rows.items()]
    with (ROOT / "data/indices/nepse.csv").open(newline="") as f:
        local = {r["date"]: r for r in csv.DictReader(f)}
    result = list(compare(local, rows))
    target = ROOT / "local-history/nepse.csv"
    target.parent.mkdir(exist_ok=True)
    with target.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames="date status current turnover open high low provider_close provider_volume provider_amount".split())
        writer.writeheader()
        writer.writerows(result)
    print(target, dict(Counter(r["status"] for r in result)))


if __name__ == "__main__":
    main()
