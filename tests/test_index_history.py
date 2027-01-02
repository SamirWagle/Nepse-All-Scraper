import csv
from datetime import date
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path

from core import indices
from index_history import compare


class IndexHistoryTests(TestCase):
    def test_recheck_sunday_preserves_existing_and_fills_sector(self):
        with TemporaryDirectory() as folder, patch.object(indices, "INDICES_DIR", Path(folder)), \
             patch.object(indices.time, "sleep"), patch.object(indices, "fetch_indices_for_date") as fetch:
            sunday = date(2026, 4, 5)
            fetch.return_value = [dict(date=str(sunday), name=s, slug=s, current="100") for s in ("nepse", "banking")]
            indices.update_indices(date(2026, 4, 4), sunday)
            fetch.assert_called_once()
            self.assertEqual(fetch.call_args.args[1], sunday)
            (Path(folder) / "banking.csv").unlink()
            fetch.return_value[0]["current"] = "120"
            indices.update_indices(sunday, sunday)
            for name in ("nepse", "banking"):
                with (Path(folder) / f"{name}.csv").open() as f:
                    self.assertEqual([r["current"] for r in csv.DictReader(f)], ["100"])

    def test_compare_keeps_both_sources(self):
        row = dict(symbol="NEPSE", date="2027-01-01", open=101, high=102, low=99, close=100, volume=12, amount=42)
        local = {row["date"]: dict(current=101, turnover=44)}
        result = list(compare(local, [row]))[0]
        self.assertEqual((result["status"], result["current"], result["provider_close"]), ("conflict", 101, 100))
        self.assertEqual((result["turnover"], result["provider_amount"]), (44, 42))
        self.assertEqual(list(compare({}, [row]))[0]["status"], "provider_only")
        self.assertEqual(list(compare(local, [dict(row, high=90)]))[0]["status"], "invalid")
        with self.assertRaises(ValueError):
            list(compare(local, [row, row]))
