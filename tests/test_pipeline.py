from cv_pipeline import pipeline


def test_source_known_companies_aggregates_and_isolates_errors(monkeypatch):
    def fake_greenhouse(slug):
        if slug == "acme":
            return [{"ats": "greenhouse", "id": "1", "title": "Data Engineer", "company": "acme",
                      "location": "Riyadh", "url": "https://x"}]
        raise ValueError("bad slug")

    monkeypatch.setattr(pipeline, "ATS_FETCHERS", {"greenhouse": fake_greenhouse})
    jobs = pipeline.source_known_companies([("greenhouse", "acme"), ("greenhouse", "badco")])
    good = [j for j in jobs if "error" not in j]
    bad = [j for j in jobs if "error" in j]
    assert len(good) == 1
    assert len(bad) == 1


def test_source_known_companies_unknown_ats_reports_error():
    jobs = pipeline.source_known_companies([("not_a_real_ats", "acme")])
    assert len(jobs) == 1
    assert "error" in jobs[0]


def test_run_pipeline_end_to_end(tmp_path, monkeypatch):
    def fake_greenhouse(slug):
        return [{"ats": "greenhouse", "id": "1", "title": "Data Engineer", "company": "acme",
                  "location": "Riyadh", "url": "https://x", "content_text": "Python and SQL role."}]

    monkeypatch.setattr(pipeline, "ATS_FETCHERS", {"greenhouse": fake_greenhouse})

    profile = {"skills": ["python", "sql"], "years_experience": 2,
               "target_locations": ["Riyadh"], "languages": {"English": "B2"}}

    result = pipeline.run_pipeline(
        ats_companies=[("greenhouse", "acme")], profile=profile, candidate_name="Test",
        registry_path=tmp_path / "registry.json", preferences_path=tmp_path / "prefs.json",
        tracker_output_path=tmp_path / "tracker.xlsx",
    )
    assert result.sourced_count == 1
    assert result.new_count == 1
    assert result.duplicate_count == 0
    assert result.tracker_path is not None
    assert (tmp_path / "tracker.xlsx").exists()
    assert len(result.active_rows) + len(result.observation_rows) == 1


def test_run_pipeline_dedupes_against_existing(tmp_path, monkeypatch):
    def fake_greenhouse(slug):
        return [{"ats": "greenhouse", "id": "1", "title": "Data Engineer", "company": "acme",
                  "location": "Riyadh", "url": "https://x", "content_text": "Python role."}]

    monkeypatch.setattr(pipeline, "ATS_FETCHERS", {"greenhouse": fake_greenhouse})
    profile = {"skills": ["python"], "years_experience": 2, "target_locations": ["Riyadh"], "languages": {}}

    existing_pairs = {("data engineer", "acme")}
    result = pipeline.run_pipeline(
        ats_companies=[("greenhouse", "acme")], profile=profile, candidate_name="Test",
        registry_path=tmp_path / "registry.json", preferences_path=tmp_path / "prefs.json",
        existing_pairs=existing_pairs,
    )
    assert result.new_count == 0
    assert result.duplicate_count == 1
