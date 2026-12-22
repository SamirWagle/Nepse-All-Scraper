"""
archive_floorsheet.py
======================
Floorsheet retention policy: keep a rolling window of recent days as flat
files in data/floorsheet/, and move anything older into monthly bundles
uploaded as GitHub Release assets. This is what keeps data/floorsheet/ (and
therefore every future git commit) from growing without bound.

For each calendar month that is entirely older than the retention window:
  1. Read every floorsheet_YYYY-MM-DD.{csv,parquet} file in that month.
  2. Concatenate them into a single compressed Parquet file.
  3. Upload it as an asset on a GitHub Release tagged "floorsheet-YYYY-MM"
     (via the `gh` CLI — must be authenticated with repo write access).
  4. Verify the upload by re-downloading the asset and checking the row
     count matches before touching anything local.
  5. Record the mapping in data/floorsheet_archive_manifest.json (date ->
     release tag + asset name), so scraper/build_api.py can still list
     these dates with a working download URL.
  6. Delete the original per-day files from data/floorsheet/.

Safety: defaults to --dry-run (prints the plan, touches nothing). Pass
--execute to actually upload, verify, and delete. Deletion only happens
after step 4's verification succeeds — if the re-downloaded bundle doesn't
match, the original files are left alone and the script aborts for that
month.

Usage:
  python scraper/archive_floorsheet.py                      # dry run
  python scraper/archive_floorsheet.py --execute             # do it
  python scraper/archive_floorsheet.py --execute --keep-days 90
"""
import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
FLOORSHEET_DIR = DATA_DIR / "floorsheet"
MANIFEST_PATH = DATA_DIR / "floorsheet_archive_manifest.json"

FLOORSHEET_FIELDS = ["date", "sn", "contract_no", "stock_symbol", "buyer", "seller", "quantity", "rate", "amount"]
FILENAME_RE = re.compile(r"^floorsheet_(\d{4}-\d{2}-\d{2})\.(csv|parquet)$")


def load_manifest():
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text())
    return {}


def save_manifest(manifest):
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def find_archivable_files(cutoff: date):
    """Group floorsheet files older than `cutoff` by year-month."""
    by_month = defaultdict(list)
    if not FLOORSHEET_DIR.exists():
        return by_month
    for f in sorted(FLOORSHEET_DIR.iterdir()):
        m = FILENAME_RE.match(f.name)
        if not m:
            continue
        day = date.fromisoformat(m.group(1))
        if day < cutoff:
            by_month[day.strftime("%Y-%m")].append((day, f))
    return by_month


def read_floorsheet_file(path: Path) -> pd.DataFrame:
    if path.suffix == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path, dtype=str)


def archive_month(month: str, files: list, dry_run: bool, manifest: dict):
    dates = sorted(d.isoformat() for d, _ in files)
    tag = f"floorsheet-{month}"
    asset_name = f"{tag}.parquet"

    print(f"\n[{month}] {len(files)} day(s): {dates[0]} .. {dates[-1]}")

    if dry_run:
        print(f"  DRY RUN — would bundle -> release '{tag}' asset '{asset_name}', then delete {len(files)} local file(s)")
        return

    frames = [read_floorsheet_file(f) for _, f in files]
    combined = pd.concat(frames, ignore_index=True)[FLOORSHEET_FIELDS].astype(str)

    bundle_path = FLOORSHEET_DIR / asset_name
    combined.to_parquet(bundle_path, index=False)
    print(f"  bundled {len(combined)} rows -> {bundle_path} ({bundle_path.stat().st_size / 1e6:.1f} MB)")

    _gh_upload_release_asset(tag, bundle_path, month)

    verified_rows = _verify_release_asset(tag, asset_name, expected_rows=len(combined))
    if verified_rows != len(combined):
        print(f"  ABORTING [{month}]: verification failed (expected {len(combined)} rows, "
              f"downloaded asset had {verified_rows}). Local files left untouched.")
        bundle_path.unlink(missing_ok=True)
        return

    manifest[month] = {"release_tag": tag, "asset_name": asset_name, "dates": dates}
    save_manifest(manifest)

    bundle_path.unlink()  # the bundle itself isn't kept locally, only on the Release
    for _, f in files:
        f.unlink()
    print(f"  OK — removed {len(files)} local file(s), manifest updated")


def _gh_upload_release_asset(tag: str, asset_path: Path, month: str):
    exists = subprocess.run(["gh", "release", "view", tag], capture_output=True).returncode == 0
    if exists:
        subprocess.run(["gh", "release", "upload", tag, str(asset_path), "--clobber"], check=True)
    else:
        subprocess.run([
            "gh", "release", "create", tag, str(asset_path),
            "--title", f"Floorsheet archive — {month}",
            "--notes", f"Daily NEPSE floorsheet data for {month}, bundled from data/floorsheet/. "
                       f"One row per trade; see README for column meanings.",
        ], check=True)


def _verify_release_asset(tag: str, asset_name: str, expected_rows: int) -> int:
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / asset_name
        subprocess.run(["gh", "release", "download", tag, "--pattern", asset_name, "--dir", tmp, "--clobber"], check=True)
        if not dest.exists():
            return -1
        return len(pd.read_parquet(dest))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--execute", action="store_true", help="Actually upload/verify/delete. Default is dry-run.")
    parser.add_argument("--keep-days", type=int, default=90, help="Rolling window size in days (default: 90)")
    args = parser.parse_args()

    cutoff = date.today() - timedelta(days=args.keep_days)
    print(f"Retention cutoff: {cutoff.isoformat()} (keeping last {args.keep_days} days locally)")

    by_month = find_archivable_files(cutoff)
    if not by_month:
        print("Nothing to archive.")
        return

    manifest = load_manifest()
    for month in sorted(by_month):
        archive_month(month, by_month[month], dry_run=not args.execute, manifest=manifest)

    if not args.execute:
        print("\nThis was a dry run — pass --execute to actually archive.")


if __name__ == "__main__":
    sys.exit(main())
