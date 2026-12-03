from cv_pipeline import discovery


def test_candidate_slugs_basic():
    slugs = discovery.candidate_slugs("Acme Corp")
    assert "acmecorp" in slugs
    assert "acme-corp" in slugs
    assert "acme" in slugs


def test_discover_company_ats_finds_match(monkeypatch):
    def fake_greenhouse(slug):
        if slug == "acme":
            return [{"ats": "greenhouse", "id": "1", "title": "Data Engineer", "company": "acme"}]
        return []

    monkeypatch.setattr(discovery, "ATS_PROBES", {"greenhouse": fake_greenhouse})
    result = discovery.discover_company_ats("Acme", slugs=["wrongslug", "acme"])
    assert result is not None
    assert result.ats == "greenhouse"
    assert result.slug == "acme"
    assert len(result.jobs) == 1


def test_discover_company_ats_no_match(monkeypatch):
    monkeypatch.setattr(discovery, "ATS_PROBES", {"greenhouse": lambda slug: []})
    result = discovery.discover_company_ats("Nonexistent Co")
    assert result is None


def test_discover_company_ats_tolerates_probe_exception(monkeypatch):
    def failing_probe(slug):
        raise ValueError("boom")

    def working_probe(slug):
        return [{"title": "Role"}] if slug == "acme" else []

    monkeypatch.setattr(discovery, "ATS_PROBES", {"broken": failing_probe, "greenhouse": working_probe})
    result = discovery.discover_company_ats("Acme", slugs=["acme"])
    assert result is not None
    assert result.ats == "greenhouse"


def test_build_discovery_queries():
    queries = discovery.build_discovery_queries(["Riyadh", "Jeddah"])
    assert "greenhouse" in queries
    assert len(queries["greenhouse"]) == 2
    assert "Riyadh" in queries["greenhouse"][0]


def test_extract_static_bundle_data():
    html = '<html><script src="/assets/app.js"></script></html>'
    fake_bundle = 'const data = [{"name": "Acme", "id": 1}, {"name": "OtherCo", "id": 2}];'

    def fake_fetcher(src):
        assert src == "/assets/app.js"
        return fake_bundle

    records = discovery.extract_static_bundle_data(html, fake_fetcher)
    assert len(records) == 2
    assert '"name": "Acme"' in records[0]


def test_fix_js_literal():
    fixed = discovery.fix_js_literal('{name: "Acme", id: 1,}')
    import json
    parsed = json.loads(fixed)
    assert parsed == {"name": "Acme", "id": 1}
