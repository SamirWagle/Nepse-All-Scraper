"""
detect_new_companies.py
========================
Diff the live ShareSansar "today-share-price" roster against company_list.json
to find currently-listed symbols we're not tracking yet (and, informationally,
symbols we track that no longer show up live — may be delisted/suspended).

This is a read-only report. It does not modify company_list.json; add any new
symbols by hand (or script it) after reviewing the output, then run:
  python run_daily.py --new-only
  python run_github_actions.py --dividends --right-shares
for just the new symbols to backfill their history.

Usage:
  python scraper/detect_new_companies.py
"""
import json
import sys
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
COMPANY_LIST = Path(__file__).resolve().parent / "company_list.json"
LIVE_ROSTER_URL = "https://www.sharesansar.com/today-share-price"


def fetch_live_symbols():
    """Scrape the set of currently-listed symbols from ShareSansar's live roster."""
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0"})
    resp = session.get(LIVE_ROSTER_URL, timeout=30)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    table = soup.find("table", id="headFixed")
    if not table:
        raise RuntimeError("Could not find the live roster table — page layout may have changed.")

    symbols = set()
    for row in table.find("tbody").find_all("tr"):
        a = row.find("a")
        if a:
            symbols.add(a.get_text(strip=True).upper())
    return symbols


def main():
    live = fetch_live_symbols()
    tracked = set(json.load(open(COMPANY_LIST)))

    new_symbols = sorted(live - tracked)
    stale_symbols = sorted(tracked - live)

    print(f"Live roster: {len(live)} symbols. Tracked: {len(tracked)} symbols.\n")

    if new_symbols:
        print(f"NEW — live but not in company_list.json ({len(new_symbols)}):")
        for s in new_symbols:
            print(f"  {s}")
    else:
        print("No new symbols — company_list.json is up to date.")

    print()
    if stale_symbols:
        print(f"STALE — tracked but not in today's live roster ({len(stale_symbols)}):")
        print("  (may be delisted, suspended, or simply didn't trade today — not necessarily an error)")
        for s in stale_symbols:
            print(f"  {s}")

    return 1 if new_symbols else 0


if __name__ == "__main__":
    sys.exit(main())
