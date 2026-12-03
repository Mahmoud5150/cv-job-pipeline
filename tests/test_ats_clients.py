import json
from types import SimpleNamespace

from cv_pipeline import ats_clients


class FakeResponse:
    def __init__(self, json_data=None, text_data=""):
        self._json = json_data
        self.text = text_data

    def json(self):
        return self._json

    def raise_for_status(self):
        pass


def test_greenhouse_jobs_parses_list(monkeypatch):
    fake = FakeResponse(json_data={"jobs": [
        {"id": 1, "title": "Data Engineer", "location": {"name": "Riyadh"},
         "absolute_url": "https://boards.greenhouse.io/acme/jobs/1", "updated_at": "2026-01-01"},
    ]})
    monkeypatch.setattr(ats_clients.requests, "get", lambda *a, **k: fake)
    jobs = ats_clients.greenhouse_jobs("acme")
    assert len(jobs) == 1
    assert jobs[0]["title"] == "Data Engineer"
    assert jobs[0]["location"] == "Riyadh"
    assert jobs[0]["ats"] == "greenhouse"


def test_lever_jobs_parses_list(monkeypatch):
    fake = FakeResponse(json_data=[
        {"id": "abc", "text": "ML Engineer", "categories": {"location": "Remote"},
         "hostedUrl": "https://jobs.lever.co/acme/abc", "createdAt": "2026-01-01"},
    ])
    monkeypatch.setattr(ats_clients.requests, "get", lambda *a, **k: fake)
    jobs = ats_clients.lever_jobs("acme")
    assert jobs[0]["title"] == "ML Engineer"
    assert jobs[0]["location"] == "Remote"


def test_smartrecruiters_jobs_passes_country_param(monkeypatch):
    captured = {}

    def fake_get(url, **kwargs):
        captured["url"] = url
        captured["params"] = kwargs.get("params")
        return FakeResponse(json_data={"content": [
            {"id": "1", "name": "AI Engineer", "location": {"city": "Riyadh"},
             "applyUrl": "https://x", "releasedDate": "2026-01-01"},
        ]})

    monkeypatch.setattr(ats_clients.requests, "get", fake_get)
    jobs = ats_clients.smartrecruiters_jobs("Acme", country="sa")
    assert captured["params"]["country"] == "sa"
    assert jobs[0]["title"] == "AI Engineer"


def test_recruitee_jobs_parses_list(monkeypatch):
    fake = FakeResponse(json_data={"offers": [
        {"id": 1, "title": "Data Analyst", "city": "Riyadh",
         "careers_apply_url": "https://acme.recruitee.com/o/1", "published_at": "2026-01-01 10:00:00 UTC"},
    ]})
    monkeypatch.setattr(ats_clients.requests, "get", lambda *a, **k: fake)
    jobs = ats_clients.recruitee_jobs("acme")
    assert jobs[0]["title"] == "Data Analyst"
    assert jobs[0]["url"] == "https://acme.recruitee.com/o/1"


def test_breezy_jobs_parses_list(monkeypatch):
    fake = FakeResponse(json_data=[
        {"id": "1", "name": "Backend Engineer", "company": {"name": "Acme"},
         "location": {"city": "Riyadh", "country": "SA"}, "url": "https://acme.breezy.hr/p/1",
         "published_date": "2026-01-01"},
    ])
    monkeypatch.setattr(ats_clients.requests, "get", lambda *a, **k: fake)
    jobs = ats_clients.breezy_jobs("acme")
    assert jobs[0]["title"] == "Backend Engineer"
    assert jobs[0]["location"] == "Riyadh, SA"


def test_jsonld_jobposting_extracts_block():
    html = """
    <html><head>
    <script type="application/ld+json">
    {"@context": "https://schema.org", "@type": "JobPosting", "title": "Data Scientist",
     "hiringOrganization": {"name": "Acme"}, "datePosted": "2026-01-01", "validThrough": "2026-02-01"}
    </script>
    </head></html>
    """
    data = ats_clients.jsonld_jobposting(html)
    assert data is not None
    assert data["title"] == "Data Scientist"
    assert data["validThrough"] == "2026-02-01"


def test_jsonld_jobposting_returns_none_when_absent():
    assert ats_clients.jsonld_jobposting("<html><body>no jobs here</body></html>") is None


def test_teamtailor_jobs_rss_parses_feed(monkeypatch):
    rss = """<?xml version="1.0"?>
    <rss><channel>
    <item><title>Data Engineer</title><link>https://acme.teamtailor.com/jobs/1</link>
    <pubDate>Thu, 01 Jan 2026 00:00:00 GMT</pubDate></item>
    </channel></rss>"""
    fake = FakeResponse(text_data=rss)
    monkeypatch.setattr(ats_clients.requests, "get", lambda *a, **k: fake)
    jobs = ats_clients.teamtailor_jobs_rss("acme")
    assert jobs[0]["title"] == "Data Engineer"
    assert jobs[0]["id"] == "1"


def test_pinpoint_jobs_parses_list(monkeypatch):
    fake = FakeResponse(json_data={"data": [
        {"id": "1", "title": "Senior DevOps Engineer", "location": {"name": "Riyadh, Saudi Arabia"},
         "url": "https://tabby.pinpointhq.com/en/postings/1", "published_at": "2026-01-01"},
    ]})
    monkeypatch.setattr(ats_clients.requests, "get", lambda *a, **k: fake)
    jobs = ats_clients.pinpoint_jobs("tabby")
    assert jobs[0]["title"] == "Senior DevOps Engineer"
    assert jobs[0]["location"] == "Riyadh, Saudi Arabia"
    assert jobs[0]["ats"] == "pinpoint"


def test_pinpoint_jobs_with_locale(monkeypatch):
    captured = {}

    def fake_get(url, **kwargs):
        captured["url"] = url
        return FakeResponse(json_data={"data": []})

    monkeypatch.setattr(ats_clients.requests, "get", fake_get)
    ats_clients.pinpoint_jobs("tabby", locale="fr")
    assert captured["url"] == "https://tabby.pinpointhq.com/fr/postings.json"


def test_bamboohr_jobs_parses_list(monkeypatch):
    fake = FakeResponse(json_data={"result": [
        {"id": "42", "jobOpeningName": "Data Analyst", "location": {"city": "Riyadh", "state": ""},
         "departmentLabel": "Data"},
    ]})
    monkeypatch.setattr(ats_clients.requests, "get", lambda *a, **k: fake)
    jobs = ats_clients.bamboohr_jobs("acme")
    assert jobs[0]["title"] == "Data Analyst"
    assert jobs[0]["location"] == "Riyadh"
    assert jobs[0]["url"] == "https://acme.bamboohr.com/careers/42"
