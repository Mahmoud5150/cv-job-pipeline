import json

from cv_pipeline.registry import JobRegistry, canonical_id, dedupe_against_existing, normalize_pair


def test_canonical_id_format():
    assert canonical_id("greenhouse", "tamara", "123") == "greenhouse:tamara:123"


def test_registry_poll_marks_new():
    registry = JobRegistry()
    diff = registry.poll([
        {"canonical_id": "greenhouse:acme:1", "title": "Data Engineer", "company": "Acme",
         "location": "Riyadh", "url": "https://x", "score": 80},
    ])
    assert len(diff["new"]) == 1
    assert diff["new"][0]["status"] == "new"


def test_registry_poll_marks_unchanged_then_closed():
    registry = JobRegistry()
    registry.poll([{"canonical_id": "greenhouse:acme:1", "title": "Data Engineer",
                     "company": "Acme", "location": "Riyadh", "url": "https://x", "score": 80}])
    # Re-poll with the same item -> unchanged
    diff = registry.poll([{"canonical_id": "greenhouse:acme:1", "title": "Data Engineer",
                            "company": "Acme", "location": "Riyadh", "url": "https://x", "score": 80}])
    assert len(diff["unchanged"]) == 1
    # Re-poll with the item missing -> closed (confirmed-close signal)
    diff = registry.poll([])
    assert len(diff["closed"]) == 1
    assert registry.entries["greenhouse:acme:1"].status == "closed"


def test_registry_poll_detects_changed():
    registry = JobRegistry()
    registry.poll([{"canonical_id": "greenhouse:acme:1", "title": "Data Engineer",
                     "company": "Acme", "location": "Riyadh", "url": "https://x", "score": 80}])
    diff = registry.poll([{"canonical_id": "greenhouse:acme:1", "title": "Senior Data Engineer",
                            "company": "Acme", "location": "Riyadh", "url": "https://x", "score": 60}])
    assert len(diff["changed"]) == 1
    assert diff["changed"][0]["title"] == "Senior Data Engineer"


def test_registry_save_and_load_roundtrip(tmp_path):
    registry = JobRegistry()
    registry.poll([{"canonical_id": "lever:acme:1", "title": "ML Engineer",
                     "company": "Acme", "location": "Remote", "url": "https://x", "score": 75}])
    path = tmp_path / "registry.json"
    registry.save(path)
    loaded = JobRegistry.load(path)
    assert "lever:acme:1" in loaded.entries
    assert loaded.entries["lever:acme:1"].title == "ML Engineer"


def test_repost_check_flags_reappearance():
    registry = JobRegistry()
    registry.poll([{"canonical_id": "greenhouse:acme:1", "title": "Data Engineer",
                     "company": "Acme", "location": "Riyadh", "url": "https://x", "score": 80}])
    registry.poll([])  # closes it
    note = registry.repost_check("greenhouse:acme:2", "Data Engineer")
    assert note is not None
    assert "Reposted" in note


def test_normalize_pair():
    assert normalize_pair("  Data Engineer ", "ACME ") == ("data engineer", "acme")


def test_dedupe_against_existing():
    existing = {("data engineer", "acme")}
    new_items = [
        {"title": "Data Engineer", "company": "Acme"},
        {"title": "ML Engineer", "company": "Acme"},
    ]
    kept, dropped = dedupe_against_existing(new_items, existing)
    assert len(kept) == 1
    assert kept[0]["title"] == "ML Engineer"
    assert len(dropped) == 1
    assert dropped[0]["title"] == "Data Engineer"
