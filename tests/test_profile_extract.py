from cv_pipeline import profile_extract

FICTIONAL_CV_TEXT = """Jane Example
jane.example@example.com
+1 555 123 4567

Summary
Software engineer with 3 years of experience in Python and SQL.

Skills
Python, SQL, Docker, Machine Learning, AWS

Experience
Backend Engineer, Acme Corp, 2021 - Present
- Built APIs using Python and Docker.

Languages
English (Native), French (B1)
"""


def test_extract_profile_contact_info():
    profile = profile_extract.extract_profile(FICTIONAL_CV_TEXT)
    assert profile.name == "Jane Example"
    assert profile.email == "jane.example@example.com"
    assert profile.phone is not None


def test_extract_profile_skills():
    profile = profile_extract.extract_profile(FICTIONAL_CV_TEXT)
    assert "python" in profile.skills
    assert "sql" in profile.skills
    assert "docker" in profile.skills
    assert "machine learning" in profile.skills
    assert "aws" in profile.skills


def test_extract_profile_years_from_explicit_statement():
    profile = profile_extract.extract_profile(FICTIONAL_CV_TEXT)
    assert profile.years_experience == 3.0


def test_extract_profile_languages():
    profile = profile_extract.extract_profile(FICTIONAL_CV_TEXT)
    assert profile.languages.get("English") == "Native"
    assert profile.languages.get("French") == "B1"


def test_extract_profile_flags_target_locations_and_star_examples_always_needs_review():
    profile = profile_extract.extract_profile(FICTIONAL_CV_TEXT)
    assert any("target_locations and star_examples" in note for note in profile.needs_review)


def test_extract_skills_matches_synonym():
    skills = profile_extract.extract_skills("I have strong ML and AI experience.",
                                              vocabulary=["machine learning", "artificial intelligence"])
    assert "machine learning" in skills
    assert "artificial intelligence" in skills


def test_estimate_years_experience_no_data():
    years, confident = profile_extract.estimate_years_experience("No dates or experience statement here.")
    assert years is None
    assert confident is False


def test_estimate_years_experience_from_date_range():
    import datetime
    years, confident = profile_extract.estimate_years_experience(
        "Worked 2020 - 2023 at a company.", today=datetime.date(2024, 1, 1)
    )
    assert years == 3.0
    assert confident is False  # inferred, not an explicit statement


def test_to_profile_dict_shape():
    profile = profile_extract.extract_profile(FICTIONAL_CV_TEXT)
    d = profile.to_profile_dict(target_locations=["Riyadh"], star_examples=[{"title": "x"}])
    assert d["target_locations"] == ["Riyadh"]
    assert d["star_examples"] == [{"title": "x"}]
    assert "skills" in d and "years_experience" in d
