from bs4 import BeautifulSoup

from core.history import ShareSansarHistoryScraper


def _cols(row_html):
    row = BeautifulSoup(f"<tr>{row_html}</tr>", "html.parser")
    return row.find_all("td")


def test_parse_row_happy_path():
    scraper = ShareSansarHistoryScraper()
    cols = _cols(
        "<td>1</td><td>2024-01-15</td><td>1,200</td><td>1,250</td>"
        "<td>1,190</td><td>1,240</td><td>1.5%</td><td>3,400</td><td>4,216,000</td>"
    )
    row = scraper._parse_row(cols)
    assert row == {
        "date": "2024-01-15",
        "open": 1200.0,
        "high": 1250.0,
        "low": 1190.0,
        "ltp": 1240.0,
        "percent_change": 1.5,
        "qty": 3400,
        "turnover": 4216000.0,
    }


def test_parse_row_handles_blank_numeric_cells():
    scraper = ShareSansarHistoryScraper()
    cols = _cols(
        "<td>1</td><td>2024-01-15</td><td></td><td></td>"
        "<td></td><td>1240</td><td>0%</td><td>0</td><td>0</td>"
    )
    row = scraper._parse_row(cols)
    assert row["open"] == 0.0
    assert row["qty"] == 0


def test_parse_row_returns_none_on_malformed_row():
    scraper = ShareSansarHistoryScraper()
    cols = _cols("<td>1</td><td>2024-01-15</td><td>not-a-number</td>")
    assert scraper._parse_row(cols) is None
