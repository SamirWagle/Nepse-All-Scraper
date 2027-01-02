<div align="center">

# 📈 NEPSE All Scraper

**A free, open-source data pipeline for the Nepal Stock Exchange.**  
Automatically scrapes prices, dividends, right shares, and floorsheet data  
for **396 listed companies** — committed to this repo every weekday via GitHub Actions.

🚀 **Live API + Swagger UI:** https://samirwagle.github.io/Nepse-All-Scraper/

[![Daily Scraper](https://github.com/SamirWagle/Nepse-All-Scraper/actions/workflows/daily_scraper.yml/badge.svg)](https://github.com/SamirWagle/Nepse-All-Scraper/actions/workflows/daily_scraper.yml)
[![Latest Scrape](https://img.shields.io/endpoint?url=https://samirwagle.github.io/Nepse-All-Scraper/docs/api/status.json&label=latest+scrape)](https://samirwagle.github.io/Nepse-All-Scraper/docs/api/status.json)
![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python&logoColor=white)
![Data Source](https://img.shields.io/badge/Source-ShareSansar%20%7C%20Merolagani-orange)
[![License](https://img.shields.io/badge/License-CC%20BY--NC%204.0-green)](LICENSE)
![Companies](https://img.shields.io/badge/Companies-396-purple)
[![Tests](https://github.com/SamirWagle/Nepse-All-Scraper/actions/workflows/test.yml/badge.svg)](https://github.com/SamirWagle/Nepse-All-Scraper/actions/workflows/test.yml)

</div>

---

## 📦 What's Inside

> This repo is **data-first**. Every weekday after NEPSE closes, GitHub Actions scrapes the latest data and commits it directly back to the `data/` folder. No database, no server — just flat files (CSV + Parquet) you can plug into anything.

| Data | Where | Updated |
|---|---|---|
| OHLC price history | `data/company-wise/{SYMBOL}/prices.csv` | Locally (run once) |
| Dividend history | `data/company-wise/{SYMBOL}/dividend.csv` | Every weekday ✅ |
| Right share history | `data/company-wise/{SYMBOL}/right-share.csv` | Every weekday ✅ |
| Full daily floorsheet | `data/floorsheet/floorsheet_YYYY-MM-DD.parquet` (rolling ~90 days; older dates archived — see below) | Every weekday ✅ |

---

## �️ Repository Layout

```
Nepse-All-Scraper/
│
├── .github/
│   └── workflows/
│       ├── daily_scraper.yml      # Runs every weekday at 6:30 PM NPT — scrape + commit
│       ├── archive_floorsheet.yml # Monthly — archives old floorsheet data to Releases
│       ├── test.yml               # Lint + test matrix + API build smoke test, on every push/PR
│       └── codeql.yml             # Security scanning
│
├── data/
│   ├── company_list.json          # 396 priority company symbols
│   ├── company_id_mapping.json    # Symbol → ShareSansar internal ID
│   ├── floorsheet_archive_manifest.json  # date -> archived Release tag/asset (see archive_floorsheet.py)
│   ├── floorsheet/
│   │   └── floorsheet_YYYY-MM-DD.parquet  # Daily floorsheet (all trades); rolling ~90-day window
│   ├── indices/
│   │   └── {slug}.csv             # NEPSE + sector index history
│   └── company-wise/
│       └── {SYMBOL}/
│           ├── prices.csv         # Full OHLC price history
│           ├── dividend.csv       # Dividend history
│           └── right-share.csv    # Right share history
│
├── scraper/
│   ├── run_github_actions.py      # ← GitHub Actions entry point (dividends, right shares, floorsheet)
│   ├── run_daily.py               # ← Local price scraper CLI
│   ├── archive_floorsheet.py      # Retention policy: bundle old floorsheet data to GitHub Releases
│   ├── detect_new_companies.py    # Diff live ShareSansar roster vs. company_list.json
│   ├── build_api.py               # Builds the static JSON API + Swagger UI in docs/
│   └── core/
│       ├── daily.py               # Orchestrates price scraping
│       ├── daily_prices.py        # Daily price summary updater
│       ├── history.py             # OHLC price history scraper
│       └── indices.py             # NEPSE + sub-index history scraper
│
└── tests/                         # pytest — fixture-driven, no live network calls
    ├── test_floorsheet.py         # Regression coverage for the date-filter + pagination bugs
    ├── test_history.py
    ├── test_archive_floorsheet.py
    ├── test_save_floorsheet.py
    ├── test_company_list.py
    └── test_misc.py
```

---

## 🤖 Automation — GitHub Actions

The workflow [`.github/workflows/daily_scraper.yml`](.github/workflows/daily_scraper.yml) runs automatically **every weekday (Mon–Fri) at 6:30 PM Nepal time** (12:45 UTC), right after NEPSE closes.

```
┌─────────────────────────────────────────────────────┐
│              GitHub Actions — Daily Run              │
├─────────────┬───────────────────────────────────────┤
│  Dividends  │  Updates dividend.csv (all 396)        │
│ Right Shares│  Updates right-share.csv (all 396)     │
│  Floorsheet │  Full day's trades from merolagani.com │
│  Commit     │  git push → data/ auto-updated in repo │
└─────────────┴───────────────────────────────────────┘
```

**Trigger manually**: `GitHub → Actions → Daily Scraper → Run workflow`

A second workflow, [`archive_floorsheet.yml`](.github/workflows/archive_floorsheet.yml), runs on the 1st of every month: anything in `data/floorsheet/` older than the ~90-day rolling window gets bundled per-month, uploaded as a GitHub Release asset, verified, then removed locally. See [`scraper/archive_floorsheet.py`](scraper/archive_floorsheet.py) and the retention note under **Public API** below.

---

## ✅ Testing

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

`.github/workflows/test.yml` runs this (plus `ruff check` and a `build_api.py` smoke test) on every push and PR to `main` — see the badge at the top. Tests are fixture-driven; nothing hits the network.

---

## ⚡ Quickstart

### Prerequisites
```bash
pip install -r requirements.txt
```

### Run the same scrape as GitHub Actions (dividends + right shares + floorsheet)
```bash
# All three in one go
python scraper/run_github_actions.py

# Or individually
python scraper/run_github_actions.py --dividends
python scraper/run_github_actions.py --right-shares
python scraper/run_github_actions.py --floorsheet

# Test floorsheet with limited pages (faster)
python scraper/run_github_actions.py --floorsheet --max-pages 3
```

### Scrape full OHLC price history (local only, first-time)
```bash
# Full history for all 396 companies — takes ~2-4 hours on first run
python scraper/run_daily.py --full-scrape

# Incremental — only fetches newer records than what's already in prices.csv
python scraper/run_daily.py --incremental

# Only process newly listed companies (new IPOs)
python scraper/run_daily.py --new-only
```

> **Why are prices local-only?**  
> Price scraping needs the existing `prices.csv` files to know where to stop (incremental logic). Run it locally once, push the data, then automation handles daily updates.

---

## 🌐 Public API (free, no auth)

Two equivalent ways to consume the data — pick whichever your client likes.

### A. Swagger / JSON via GitHub Pages

```
https://samirwagle.github.io/Nepse-All-Scraper/                 # Swagger UI
https://samirwagle.github.io/Nepse-All-Scraper/docs/openapi.json     # OpenAPI 3.1 spec
https://samirwagle.github.io/Nepse-All-Scraper/docs/api/companies.json
https://samirwagle.github.io/Nepse-All-Scraper/docs/api/latest.json
https://samirwagle.github.io/Nepse-All-Scraper/docs/api/prices/ADBL.json
https://samirwagle.github.io/Nepse-All-Scraper/docs/api/dividends/ADBL.json
https://samirwagle.github.io/Nepse-All-Scraper/docs/api/right-shares/ADBL.json
https://samirwagle.github.io/Nepse-All-Scraper/docs/api/floorsheet/index.json
https://samirwagle.github.io/Nepse-All-Scraper/docs/api/status.json  # health snapshot
```

### B. Raw CSV via jsDelivr CDN (faster, no rate limit)

[jsDelivr](https://www.jsdelivr.com/) auto-mirrors public GitHub repos on a global CDN. Same files, faster, no GitHub rate limits, automatic gzip:

```
https://cdn.jsdelivr.net/gh/SamirWagle/Nepse-All-Scraper@main/data/company_list.json
https://cdn.jsdelivr.net/gh/SamirWagle/Nepse-All-Scraper@main/data/company-wise/ADBL/prices.csv
https://cdn.jsdelivr.net/gh/SamirWagle/Nepse-All-Scraper@main/data/company-wise/ADBL/dividend.csv
https://cdn.jsdelivr.net/gh/SamirWagle/Nepse-All-Scraper@main/data/floorsheet/floorsheet_2026-05-04.parquet
```

> Symbols with `/` in the name (e.g. `GBILD86/87`) live on disk as `GBILD86-87`. Use the dashed form in URLs.

> **Floorsheet retention**: only the last ~90 days live as flat files in `data/floorsheet/` (Parquet; a few older dates predating the format switch are still `.csv`). Older dates are bundled by month and attached to a [GitHub Release](https://github.com/SamirWagle/Nepse-All-Scraper/releases) instead — use `docs/api/floorsheet/index.json` to find the right `release_url` for any given date (see [`scraper/archive_floorsheet.py`](scraper/archive_floorsheet.py)).

### Quick examples

```python
# Python
import requests
prices = requests.get("https://samirwagle.github.io/Nepse-All-Scraper/docs/api/prices/ADBL.json").json()
print(prices["count"], prices["data"][-1])
```

```js
// JavaScript / TypeScript
const r = await fetch("https://samirwagle.github.io/Nepse-All-Scraper/docs/api/latest.json");
const latest = await r.json();
console.log(latest["ADBL"]);
```

```bash
# CLI
curl https://cdn.jsdelivr.net/gh/SamirWagle/Nepse-All-Scraper@main/data/company-wise/ADBL/dividend.csv
```

---

## � Data Formats

<details>
<summary><strong>prices.csv</strong></summary>

```
date, open, high, low, ltp, percent_change, qty, turnover
2024-01-15, 1200, 1250, 1190, 1240, +1.5%, 3400, 4216000
```

</details>

<details>
<summary><strong>dividend.csv</strong></summary>

```
fiscal_year, bonus_share, cash_dividend, total_dividend, book_closure_date
2079/80, 10%, 5%, 15%, 2023-12-01
```

</details>

<details>
<summary><strong>right-share.csv</strong></summary>

```
ratio, total_units, issue_price, opening_date, closing_date, status, issue_manager
1:1, 5000000, 100, 2023-11-01, 2023-11-15, Closed, XYZ Capital
```

</details>

<details>
<summary><strong>floorsheet_YYYY-MM-DD.parquet</strong> (same columns as the legacy .csv files)</summary>

```
date, sn, contract_no, stock_symbol, buyer, seller, quantity, rate, amount
2024-01-15, 1, 100012345, ADBL, 21, 42, 500, 1240, 620000
```

</details>

---

## ⚙️ How Incremental Scraping Works

```
prices.csv                    ShareSansar AJAX
─────────────                 ──────────────────
Latest date: 2024-01-10  →   Stop fetching when
                              record date ≤ 2024-01-10

Result: Only 1-2 pages fetched instead of 70+
```

`history.py` reads the most recent date from the existing `prices.csv`, passes it as a `stop_date` to the paginator, and halts the moment it hits older data. This makes daily updates take seconds instead of hours.

---

## 🚀 First-Time Setup

```bash
# 1. Clone the repo
git clone https://github.com/SamirWagle/Nepse-All-Scraper.git
cd Nepse-All-Scraper

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the full price history scrape (one-time, takes 2-4 hours)
python scraper/run_daily.py --full-scrape

# 4. Push everything to the repo
git add data/
git commit -m "chore: initial data load"
git push
```

From that point on, GitHub Actions handles everything automatically every weekday. ✅

---

## 🗺️ Roadmap

- [x] **Phase 1** — NEPSE Scraper (prices, dividends, right shares, floorsheet)
- [x] **Phase 2** — GitHub Actions automation + incremental updates
- [ ] **Phase 3** — Frontend / API layer

Want to help build Phase 3? **PRs are welcome.**

---

## ⚠️ Disclaimer

> This project is for **educational purposes only**.  
> Data is sourced from publicly available websites (ShareSansar, Merolagani).  
> Not financial advice. Do your own research before making investment decisions.

---

<div align="center">

Made with ❤️ for the Nepali investor community

</div>
### Historical index checks

The index CSV records closing levels, changes and turnover. Historical Sundays can be rechecked with
`cd scraper && python -m core.indices --start 2026-04-05 --end 2026-04-05`.
Rechecks request each non-Saturday in the range and add missing rows per index, preserving saved values.

From the repository root, run `python scraper/index_history.py /path/to/nepse-daily.json` with an authorized
daily history export or Nepsy cache. Review `local-history/nepse.csv` for missing dates, flat bars and
differences above 0.01 points or outside the daily range. A provider-only date needs verification before
backfill. Volume and turnover stay separate. The comparison stays outside published data and docs.

[Unofficial Chukul request example](chukul-history.openapi.json) describes one observed request.
It is independent of the scraper's own Swagger API. No provider credentials or datasets are bundled.

### Private market backups (opt-in)

Only enable sources you have permission to automate and archive. Public read access does not grant redistribution rights.
The collector writes to ignored `local-history/feeds/`. It never modifies the public CSV, Pages API or releases.

| Source | Collected data | Limitations |
|---|---|---|
| Chukul | Daily history by symbol, including NEPSE | Provider volume and turnover kept separate. Flat rows flagged, invalid bars excluded. |
| Nepalytix | Intraday OHLCV for stocks and NEPSE, index snapshots, market totals, stock floorsheet summaries with top trades and minute amounts | Index volume represents turnover. Untimed trades stay in null buckets. Intraday totals can differ from daily records. |

Examples from the repository root after installing requirements:

```sh
python scraper/market_feeds.py --source chukul --source nepalytix --symbols NEPSE BBC NABIL
python scraper/market_feeds.py --source nepalytix --symbols NEPSE --minutes 5 --start 2027-01-01 --end 2027-01-01
python scraper/market_feeds.py --source chukul --symbols NEPSE --start 2010-01-01 --end 2027-01-01
```

Default session is the latest date in `data/indices/nepse.csv`. Explicit date ranges skip latest-only snapshots.
Use short intraday ranges (one request per day per symbol, including holidays). Empty sessions report failure.
Supported minute intervals are 1, 5, 15 and 60. Parquet timestamps are Unix seconds. Days use Asia/Kathmandu.
Daily history merges locally by date. Intraday files retain the last successful snapshot if a response loses timestamps.
No provider data is used to overwrite official closes. Missing, invalid or blocked feeds fail visibly while other feeds continue.

**Optional GitHub Actions backup.** Private market backups runs after Daily Scraper succeeds or by manual dispatch on main.
It is disabled by default. For authorized unattended collection, use a dedicated private Cloudflare R2 bucket
with public access disabled and a bucket-scoped write key. Set these GitHub Actions variables:

- `PRIVATE_FEED_SOURCES` — approved sources separated by spaces, e.g. `chukul nepalytix`
- `PRIVATE_FEED_SYMBOLS` — space-separated watchlist, defaults to `NEPSE`
- `FEEDS_R2_ACCOUNT_ID` and `FEEDS_R2_BUCKET` — destination
- `PRIVATE_FEEDS_ENABLED` — set to `true` last

Store `FEEDS_R2_ACCESS_KEY_ID` and `FEEDS_R2_SECRET_ACCESS_KEY` as Actions secrets.
The job uploads successful files under `market/<session>/`, including partial successes on a failed run.
Separate fresh runners produce one daily partition per run. This is an end-of-day backup, not a live polling service.
