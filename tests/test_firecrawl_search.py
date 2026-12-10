import pytest

from cv_pipeline import firecrawl_search


class FakeResponse:
    def __init__(self, json_data):
        self._json = json_data

    def json(self):
        return self._json


def test_firecrawl_search_parses_results(monkeypatch):
    fake = FakeResponse({"success": True, "data": [
        {"title": "AI Engineer @ Acme", "url": "https://boards.greenhouse.io/acme/jobs/1",
         "description": "We're hiring...", "highlights": ["Riyadh"]},
    ]})
    monkeypatch.setattr(firecrawl_search.requests, "post", lambda *a, **k: fake)
    hits = firecrawl_search.firecrawl_search("AI engineer Riyadh")
    assert len(hits) == 1
    assert hits[0].title == "AI Engineer @ Acme"
    assert hits[0].highlights == ["Riyadh"]


def test_firecrawl_search_includes_scrape_options_when_requested(monkeypatch):
    captured = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        captured["json"] = json
        return FakeResponse({"success": True, "data": []})

    monkeypatch.setattr(firecrawl_search.requests, "post", fake_post)
    firecrawl_search.firecrawl_search("query", scrape_markdown=True)
    assert captured["json"]["scrapeOptions"] == {"formats": ["markdown"]}


def test_firecrawl_search_sends_auth_header_when_key_given(monkeypatch):
    captured = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        captured["headers"] = headers
        return FakeResponse({"success": True, "data": []})

    monkeypatch.setattr(firecrawl_search.requests, "post", fake_post)
    firecrawl_search.firecrawl_search("query", api_key="fc-test-key")
    assert captured["headers"]["Authorization"] == "Bearer fc-test-key"


def test_firecrawl_search_raises_auth_error_on_vpn_block(monkeypatch):
    fake = FakeResponse({
        "success": False,
        "error": "Unfortunately, your IP address looks like a VPN or proxy, so Firecrawl can't be used without an API key from here.",
    })
    monkeypatch.setattr(firecrawl_search.requests, "post", lambda *a, **k: fake)
    with pytest.raises(firecrawl_search.FirecrawlAuthError):
        firecrawl_search.firecrawl_search("query")


def test_firecrawl_search_raises_generic_runtime_error_on_other_failure(monkeypatch):
    fake = FakeResponse({"success": False, "error": "Rate limit exceeded"})
    monkeypatch.setattr(firecrawl_search.requests, "post", lambda *a, **k: fake)
    with pytest.raises(RuntimeError):
        firecrawl_search.firecrawl_search("query")


def test_run_discovery_queries_aggregates_per_ats(monkeypatch):
    def fake_post(url, json=None, headers=None, timeout=None):
        return FakeResponse({"success": True, "data": [
            {"title": f"Hit for {json['query']}", "url": "https://x", "description": ""},
        ]})

    monkeypatch.setattr(firecrawl_search.requests, "post", fake_post)
    result = firecrawl_search.run_discovery_queries({
        "greenhouse": ['site:boards.greenhouse.io "Riyadh"', 'site:boards.greenhouse.io "Jeddah"'],
        "lever": ['site:jobs.lever.co "Riyadh"'],
    })
    assert len(result["greenhouse"]) == 2
    assert len(result["lever"]) == 1


def test_run_discovery_queries_propagates_auth_error(monkeypatch):
    fake = FakeResponse({"success": False, "error": "no API key, looks like a VPN or proxy"})
    monkeypatch.setattr(firecrawl_search.requests, "post", lambda *a, **k: fake)
    with pytest.raises(firecrawl_search.FirecrawlAuthError):
        firecrawl_search.run_discovery_queries({"greenhouse": ["query"]})


def test_search_news_uses_news_category(monkeypatch):
    captured = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        captured["json"] = json
        return FakeResponse({"success": True, "data": [
            {"title": "Acme raises Series A", "url": "https://x", "description": ""},
        ]})

    monkeypatch.setattr(firecrawl_search.requests, "post", fake_post)
    hits = firecrawl_search.search_news("Saudi AI startup funding")
    assert captured["json"]["categories"] == ["news"]
    assert hits[0].title == "Acme raises Series A"
