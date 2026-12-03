from cv_pipeline import status_sync


def test_infer_status_update_rejected():
    update = status_sync.infer_status_update(
        "Your application", "Unfortunately, we have decided not to proceed with your application."
    )
    assert update is not None
    assert update.status == "Rejected"
    assert update.confidence == "high"


def test_infer_status_update_offer():
    update = status_sync.infer_status_update("Great news", "We are pleased to offer you the position.")
    assert update.status == "Offer"


def test_infer_status_update_interview():
    update = status_sync.infer_status_update("Next steps", "We would like to invite you for an interview.")
    assert update.status == "Interview"


def test_infer_status_update_applied():
    update = status_sync.infer_status_update("Thanks", "Thank you for applying to this role.")
    assert update.status == "Applied"


def test_infer_status_update_none_when_no_match():
    update = status_sync.infer_status_update("Hello", "Just checking in, nothing specific.")
    assert update is None


def test_infer_updates_for_batch_only_returns_matches():
    messages = [
        {"id": "1", "subject": "Update", "body": "Unfortunately we will not be moving forward."},
        {"id": "2", "subject": "Hi", "body": "Nothing relevant."},
    ]
    results = status_sync.infer_updates_for_batch(messages)
    assert len(results) == 1
    assert results[0]["id"] == "1"
    assert results[0]["inferred_status"] == "Rejected"
