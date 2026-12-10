from cv_pipeline import job_boards


class FakeResponse:
    def __init__(self, json_data=None, status_code=200, content=b"{}"):
        self._json = json_data
        self.status_code = status_code
        self.content = content

    def json(self):
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def test_remoteok_jobs_skips_legal_notice_entry(monkeypatch):
    fake = FakeResponse(json_data=[
        {"legal": "API Terms of Service..."},
        {"id": "123", "position": "AI Engineer", "company": "Acme", "location": "Worldwide",
         "url": "https://remoteok.com/remote-jobs/123", "tags": ["ai", "python"], "date": "2026-01-01"},
    ])
    monkeypatch.setattr(job_boards.requests, "get", lambda *a, **k: fake)
    jobs = job_boards.remoteok_jobs()
    assert len(jobs) == 1
    assert jobs[0]["title"] == "AI Engineer"
    assert jobs[0]["attribution_required"] is True


def test_himalayas_jobs_passes_cursor(monkeypatch):
    captured = {}

    def fake_get(url, **kwargs):
        captured["url"] = url
        captured["params"] = kwargs.get("params")
        return FakeResponse(json_data={"jobs": [], "nextCursor": "abc", "totalCount": 0})

    monkeypatch.setattr(job_boards.requests, "get", fake_get)
    result = job_boards.himalayas_jobs(limit=10, cursor="xyz")
    assert captured["url"] == "https://himalayas.app/jobs/api"
    assert captured["params"] == {"limit": 10, "cursor": "xyz"}
    assert result["nextCursor"] == "abc"


def test_himalayas_jobs_flat_normalizes(monkeypatch):
    fake = FakeResponse(json_data={"jobs": [
        {"title": "ML Engineer", "companyName": "Acme", "companySlug": "acme",
         "locationRestrictions": [], "minSalary": 100000, "maxSalary": 150000,
         "seniority": ["Mid-level"], "employmentType": "Full Time"},
    ]})
    monkeypatch.setattr(job_boards.requests, "get", lambda *a, **k: fake)
    jobs = job_boards.himalayas_jobs_flat()
    assert jobs[0]["title"] == "ML Engineer"
    assert jobs[0]["company"] == "Acme"


def test_himalayas_search_jobs_builds_params_and_returns_jobs_list(monkeypatch):
    captured = {}

    def fake_get(url, **kwargs):
        captured["url"] = url
        captured["params"] = kwargs.get("params")
        return FakeResponse(json_data={"jobs": [{"title": "Data Engineer"}], "totalCount": 1})

    monkeypatch.setattr(job_boards.requests, "get", fake_get)
    jobs = job_boards.himalayas_search_jobs(
        query="data engineer", country="SA", worldwide=True, seniority="Senior",
        sort="recent", page=2, exclude_ai_training=True,
    )
    assert captured["url"] == "https://himalayas.app/jobs/api/search"
    assert captured["params"]["q"] == "data engineer"
    assert captured["params"]["country"] == "SA"
    assert captured["params"]["worldwide"] == "true"
    assert captured["params"]["ai_training"] == "hide"
    assert len(jobs) == 1
    assert jobs[0]["title"] == "Data Engineer"


def test_himalayas_check_job_open_returns_open(monkeypatch):
    fake = FakeResponse(json_data={"job": {"title": "Engineer"}}, status_code=200)
    monkeypatch.setattr(job_boards.requests, "get", lambda *a, **k: fake)
    result = job_boards.himalayas_check_job_open("acme", "engineer")
    assert result["status"] == "open"
    assert result["job"]["title"] == "Engineer"


def test_himalayas_check_job_open_returns_closed_with_expiry(monkeypatch):
    fake = FakeResponse(json_data={"expiryDate": "2026-12-01"}, status_code=410,
                         content=b'{"expiryDate": "2026-12-01"}')
    monkeypatch.setattr(job_boards.requests, "get", lambda *a, **k: fake)
    result = job_boards.himalayas_check_job_open("acme", "engineer")
    assert result["status"] == "closed"
    assert result["expiry_date"] == "2026-12-01"


def test_himalayas_check_job_open_returns_not_found(monkeypatch):
    fake = FakeResponse(status_code=404)
    monkeypatch.setattr(job_boards.requests, "get", lambda *a, **k: fake)
    result = job_boards.himalayas_check_job_open("acme", "nonexistent")
    assert result["status"] == "not_found"


def test_hn_latest_who_is_hiring_thread_finds_match(monkeypatch):
    fake = FakeResponse(json_data={"hits": [
        {"objectID": "1", "title": "Ask HN: Who wants to be hired? (December 2026)", "created_at": "2026-12-01"},
        {"objectID": "2", "title": "Ask HN: Who is hiring? (December 2026)", "created_at": "2026-12-01"},
    ]})
    monkeypatch.setattr(job_boards.requests, "get", lambda *a, **k: fake)
    thread = job_boards.hn_latest_who_is_hiring_thread()
    assert thread is not None
    assert thread["objectID"] == "2"


def test_hn_latest_who_is_hiring_thread_none_when_no_match(monkeypatch):
    fake = FakeResponse(json_data={"hits": []})
    monkeypatch.setattr(job_boards.requests, "get", lambda *a, **k: fake)
    assert job_boards.hn_latest_who_is_hiring_thread() is None


def test_hn_search_thread_comments_strips_html(monkeypatch):
    fake = FakeResponse(json_data={"hits": [
        {"objectID": "99", "author": "founder1",
         "comment_text": "Acme | AI Engineer | <a href='x'>REMOTE</a> | Full-time",
         "created_at": "2026-12-02"},
    ]})
    monkeypatch.setattr(job_boards.requests, "get", lambda *a, **k: fake)
    results = job_boards.hn_search_thread_comments("12345", "AI Engineer")
    assert len(results) == 1
    assert "<a" not in results[0]["text"]
    assert "REMOTE" in results[0]["text"]
    assert results[0]["url"] == "https://news.ycombinator.com/item?id=99"


def test_hn_search_latest_who_is_hiring_chains_calls(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        if "search_by_date" in url:
            return FakeResponse(json_data={"hits": [
                {"objectID": "42", "title": "Ask HN: Who is hiring? (December 2026)", "created_at": "2026-12-01"},
            ]})
        return FakeResponse(json_data={"hits": [{"objectID": "1", "author": "a", "comment_text": "AI role", "created_at": "x"}]})

    monkeypatch.setattr(job_boards.requests, "get", fake_get)
    results = job_boards.hn_search_latest_who_is_hiring("AI Engineer")
    assert len(calls) == 2
    assert len(results) == 1


def test_hn_search_latest_who_is_hiring_empty_when_no_thread(monkeypatch):
    fake = FakeResponse(json_data={"hits": []})
    monkeypatch.setattr(job_boards.requests, "get", lambda *a, **k: fake)
    assert job_boards.hn_search_latest_who_is_hiring("AI Engineer") == []
