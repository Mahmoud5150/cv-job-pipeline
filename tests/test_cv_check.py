from cv_pipeline import cv_check


def test_check_ats_compatibility_all_good():
    cv_text = "John Doe\njohn@example.com\nSkills: Python, SQL, Docker\nExperience with APIs and cloud."
    result = cv_check.check_ats_compatibility(
        cv_text, contact_fields={"email": "john@example.com"},
        posting_keywords=["python", "sql", "docker"],
        profile_keywords=["python", "sql", "docker", "api", "cloud"],
    )
    assert result.text_extractable is True
    assert result.contact_fields_found["email"] is True
    assert result.unsupported_gap_keywords == []
    assert result.warnings == []


def test_check_ats_compatibility_flags_missing_contact():
    cv_text = "Skills: Python"
    result = cv_check.check_ats_compatibility(
        cv_text, contact_fields={"email": "john@example.com"},
        posting_keywords=["python"], profile_keywords=["python"],
    )
    assert result.contact_fields_found["email"] is False
    assert any("Contact field" in w for w in result.warnings)


def test_check_ats_compatibility_flags_unsupported_gap_not_invented():
    cv_text = "Skills: Python"
    result = cv_check.check_ats_compatibility(
        cv_text, contact_fields={}, posting_keywords=["python", "kubernetes"],
        profile_keywords=["python"],  # kubernetes genuinely not in the profile
    )
    assert "kubernetes" in result.unsupported_gap_keywords
    assert "kubernetes" not in result.supported_missing_keywords


def test_check_ats_compatibility_supported_missing_keyword():
    cv_text = "Skills: Python"  # SQL is in the profile but wasn't written into this draft
    result = cv_check.check_ats_compatibility(
        cv_text, contact_fields={}, posting_keywords=["python", "sql"],
        profile_keywords=["python", "sql"],
    )
    assert "sql" in result.supported_missing_keywords


def test_check_ats_compatibility_flags_blank_text():
    result = cv_check.check_ats_compatibility(
        "   ", contact_fields={}, posting_keywords=[], profile_keywords=[],
    )
    assert result.text_extractable is False
    assert any("BLANK" in w for w in result.warnings)


def test_diff_cv_changes():
    diff = cv_check.diff_cv_changes("Line one\nLine two\n", "Line one\nLine two changed\n")
    assert any("Line two changed" in line for line in diff)
