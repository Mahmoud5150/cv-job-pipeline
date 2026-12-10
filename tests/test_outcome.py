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


# --- Ghost detection (lesson from a sibling project's 21-day rule) ---

def _backdate(event, days):
    from datetime import datetime, timedelta, timezone
    event.timestamp = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def test_is_ghosted_true_after_threshold_with_no_reply():
    tracker = OutcomeTracker()
    event = tracker.log_event("job1", "Engineer", "Acme", "Applied")
    _backdate(event, 25)
    assert tracker.is_ghosted("job1") is True


def test_is_ghosted_false_before_threshold():
    tracker = OutcomeTracker()
    event = tracker.log_event("job1", "Engineer", "Acme", "Applied")
    _backdate(event, 5)
    assert tracker.is_ghosted("job1") is False


def test_is_ghosted_respects_custom_threshold():
    tracker = OutcomeTracker()
    event = tracker.log_event("job1", "Engineer", "Acme", "Applied")
    _backdate(event, 10)
    assert tracker.is_ghosted("job1", threshold_days=7) is True
    assert tracker.is_ghosted("job1", threshold_days=14) is False


def test_is_ghosted_false_once_terminal_status_reached():
    tracker = OutcomeTracker()
    event = tracker.log_event("job1", "Engineer", "Acme", "Applied")
    _backdate(event, 40)
    tracker.log_event("job1", "Engineer", "Acme", "Rejected")
    assert tracker.is_ghosted("job1") is False


def test_ghosted_jobs_lists_only_ghosted_with_days_quiet():
    tracker = OutcomeTracker()
    e1 = tracker.log_event("job1", "Engineer", "Acme", "Applied")
    _backdate(e1, 30)
    e2 = tracker.log_event("job2", "Analyst", "Beta", "Applied")
    _backdate(e2, 3)
    result = tracker.ghosted_jobs()
    assert len(result) == 1
    assert result[0]["job_id"] == "job1"
    assert result[0]["days_quiet"] >= 30
