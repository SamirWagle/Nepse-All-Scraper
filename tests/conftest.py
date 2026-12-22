import sys
from pathlib import Path

SCRAPER_DIR = Path(__file__).resolve().parent.parent / "scraper"
if str(SCRAPER_DIR) not in sys.path:
    sys.path.insert(0, str(SCRAPER_DIR))

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def load_fixture(*parts):
    return (FIXTURES_DIR.joinpath(*parts)).read_text(encoding="utf-8")
