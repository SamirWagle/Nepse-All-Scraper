"""
Regression tests for scrape_floorsheet() in scraper/run_github_actions.py.

Covers the two real bugs found while working issue #7:
  1. The merolagani date filter is a *visible* text field, not hidden, so it
     must be re-submitted on every pagination POST or the site silently falls
     back to today's floorsheet past page 1.
  2. merolagani's own pagination can drop rows at page boundaries; the
     integrity check (scraped total vs. the page's own reported total) must
     catch that instead of silently under-counting.

No real network calls are made — a fake session replays canned HTML fixtures
and records every request so we can assert on exactly what was sent.
"""
import datetime

import run_github_actions as rga
from conftest import load_fixture


class FakeResponse:
    def __init__(self, text, status_code=200):
        self.text = text
        self.status_code = status_code


class FakeSession:
    """Replays a fixed sequence of responses to .get()/.post() calls and
    records every call (url, data payload) for later assertions."""

    def __init__(self, responses):
        self.headers = {}
        self._responses = list(responses)
        self.calls = []

    def _next(self, method, url, data=None):
        self.calls.append({"method": method, "url": url, "data": data})
        return FakeResponse(self._responses.pop(0))

    def get(self, url, timeout=None):
        return self._next("GET", url)

    def post(self, url, data=None, timeout=None):
        return self._next("POST", url, data)


def _patch_session(monkeypatch, responses):
    fake = FakeSession(responses)
    monkeypatch.setattr(rga, "make_session", lambda: fake)
    return fake


def test_date_filter_is_pinned_on_every_pagination_request(monkeypatch):
    """The regression test for the core bug: page 2's POST payload must carry
    the originally-requested date, not just whatever the hidden fields say."""
    responses = [
        load_fixture("floorsheet", "initial.html"),
        load_fixture("floorsheet", "page1.html"),
        load_fixture("floorsheet", "page2.html"),
    ]
    fake = _patch_session(monkeypatch, responses)

    target = datetime.date(2015, 6, 15)
    records, status = rga.scrape_floorsheet(target_date=target)

    assert status == "ok"
    assert len(records) == 5
    assert all(r["date"] == "2015-06-15" for r in records)

    post_calls = [c for c in fake.calls if c["method"] == "POST"]
    assert len(post_calls) == 2, "expected one search POST and one pagination POST"

    search_payload, pagination_payload = post_calls[0]["data"], post_calls[1]["data"]
    for payload in (search_payload, pagination_payload):
        assert payload[rga.FLOORSHEET_DATE_FIELD] == "06/15/2015"


def test_without_the_fix_pagination_would_silently_return_todays_data(monkeypatch):
    """Documents what the bug looked like: if page 2 doesn't carry the date
    filter, merolagani returns today's floorsheet instead. This fixture is
    what that response looked like in practice (captured while diagnosing
    issue #7) — included so the failure mode stays legible even after the
    fix, not to exercise current code."""
    page2_buggy = load_fixture("floorsheet", "page2_today_fallback.html")
    assert "202612220050001" in page2_buggy  # today's contract number, not 2015's
    assert "201506152584604" not in page2_buggy


def test_no_data_short_circuits_without_pagination(monkeypatch):
    responses = [
        load_fixture("floorsheet", "initial.html"),
        load_fixture("floorsheet", "no_data.html"),
    ]
    fake = _patch_session(monkeypatch, responses)

    records, status = rga.scrape_floorsheet(target_date=datetime.date(2016, 2, 21))

    assert status == "no_data"
    assert records == []
    # only the initial GET + one search POST — no pagination attempted
    assert len(fake.calls) == 2


def test_integrity_check_flags_row_loss_at_page_boundary(monkeypatch, caplog):
    responses = [
        load_fixture("floorsheet", "initial.html"),
        load_fixture("floorsheet", "page1.html"),
        load_fixture("floorsheet", "page2_missing_row.html"),
    ]
    _patch_session(monkeypatch, responses)

    with caplog.at_level("WARNING"):
        records, status = rga.scrape_floorsheet(target_date=datetime.date(2015, 6, 15))

    assert status == "ok"
    assert len(records) == 4  # SN 5 silently missing, same shape as the real merolagani bug
    assert any("MISMATCH" in r.message for r in caplog.records)


def test_integrity_check_passes_when_totals_match(monkeypatch, caplog):
    responses = [
        load_fixture("floorsheet", "initial.html"),
        load_fixture("floorsheet", "page1.html"),
        load_fixture("floorsheet", "page2.html"),
    ]
    _patch_session(monkeypatch, responses)

    with caplog.at_level("WARNING"):
        records, status = rga.scrape_floorsheet(target_date=datetime.date(2015, 6, 15))

    assert status == "ok"
    assert len(records) == 5
    assert not any("MISMATCH" in r.message for r in caplog.records)
