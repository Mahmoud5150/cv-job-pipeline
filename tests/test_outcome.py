import pytest

from cv_pipeline.outcome import OutcomeTracker, draft_followup


def test_log_event_and_current_status():
    tracker = OutcomeTracker()
    tracker.log_event("job1", "Data Engineer", "Acme", "Applied")
    tracker.log_event("job1", "Data Engineer", "Acme", "Interview")
    assert tracker.current_status("job1") == "Interview"
    assert len(tracker.history_for("job1")) == 2


def test_log_event_rejects_invalid_status():
    tracker = OutcomeTracker()
    with pytest.raises(ValueError):
        tracker.log_event("job1", "Data Engineer", "Acme", "Ghosted")


def test_save_and_load_roundtrip(tmp_path):
    tracker = OutcomeTracker()
    tracker.log_event("job1", "Data Engineer", "Acme", "Applied", note="via Greenhouse")
    path = tmp_path / "outcomes.json"
    tracker.save(path)
    loaded = OutcomeTracker.load(path)
    assert loaded.current_status("job1") == "Applied"
    assert loaded.history_for("job1")[0].note == "via Greenhouse"


def test_draft_followup_never_sends_only_returns_text():
    text = draft_followup("Data Engineer", "Acme", "2026-01-01", "Jane Doe", contact_first_name="Sam")
    assert "Data Engineer" in text
    assert "Acme" in text
    assert "Jane Doe" in text
    assert "Sam" in text


def test_archive_materials(tmp_path):
    from cv_pipeline.outcome import archive_materials
    cv_file = tmp_path / "cv.txt"
    cv_file.write_text("fake cv content")
    dest = archive_materials("job1", [cv_file], tmp_path / "archive")
    assert (dest / "cv.txt").exists()
    assert (dest / "cv.txt").read_text() == "fake cv content"
