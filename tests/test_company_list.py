import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
COMPANY_LIST_PATHS = [
    REPO_ROOT / "data" / "company_list.json",
    REPO_ROOT / "scraper" / "company_list.json",
]


def test_company_list_files_are_valid_and_consistent():
    lists = [json.loads(p.read_text()) for p in COMPANY_LIST_PATHS]

    for path, symbols in zip(COMPANY_LIST_PATHS, lists):
        assert isinstance(symbols, list), f"{path} is not a JSON list"
        assert symbols, f"{path} is empty"
        assert len(symbols) == len(set(symbols)), f"{path} has duplicate symbols"
        assert all(isinstance(s, str) and s.strip() == s and s for s in symbols), (
            f"{path} has an empty or whitespace-padded symbol"
        )

    # data/company_list.json and scraper/company_list.json are meant to be the
    # same priority list (see run_github_actions.load_priority_companies vs.
    # core/daily.DailyScraperManager.get_priority_companies) — they must stay in sync.
    assert set(lists[0]) == set(lists[1]), (
        "data/company_list.json and scraper/company_list.json have drifted apart"
    )
