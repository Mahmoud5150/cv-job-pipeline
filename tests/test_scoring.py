from cv_pipeline import scoring


def test_location_gate_pass_on_target_city():
    result = scoring.location_gate(["Riyadh", "Jeddah"], "Riyadh, Saudi Arabia")
    assert result.status == "PASS"


def test_location_gate_flag_on_mismatch_benefit_of_doubt():
    result = scoring.location_gate(["Riyadh"], "Cairo, Egypt")
    assert result.status == "FLAG"  # never silently FAIL/drop per the skill's benefit-of-the-doubt rule


def test_location_gate_pass_on_remote():
    result = scoring.location_gate(["Riyadh"], "Remote")
    assert result.status == "PASS"


def test_language_gate_fail_when_not_declared():
    result = scoring.language_gate({"English": "B2"}, {"French": "B1"})
    assert result.status == "FAIL"


def test_language_gate_flag_when_bar_higher():
    result = scoring.language_gate({"English": "B2"}, {"English": "C1"})
    assert result.status == "FLAG"


def test_language_gate_pass_when_sufficient():
    result = scoring.language_gate({"English": "C1"}, {"English": "B2"})
    assert result.status == "PASS"


def test_technical_skills_score_full_overlap():
    score = scoring.technical_skills_score(["python", "sql"], "We need Python and SQL experience.")
    assert score == 100.0


def test_technical_skills_score_no_overlap():
    score = scoring.technical_skills_score(["cobol"], "We need Python and SQL experience.")
    assert score == 0.0


def test_experience_match_score_no_requirement_is_neutral():
    assert scoring.experience_match_score(2, None) == 70.0


def test_experience_match_score_meets_bar():
    assert scoring.experience_match_score(5, 3) == 90.0


def test_experience_match_score_close_miss():
    assert scoring.experience_match_score(2, 3) == 55.0


def test_compute_fit_partial_when_no_behavioral_data():
    result = scoring.compute_fit(
        candidate_skills=["python", "sql"], candidate_years=2,
        candidate_target_locations=["Riyadh"], candidate_languages={"English": "B2"},
        posting_text="Python and SQL role in Riyadh, 2+ years required.",
        posting_location="Riyadh", posting_required_years=2,
    )
    assert result.partial is True
    assert result.total_score is not None
    assert "behavioral_fit" not in result.dimension_scores
    assert result.verdict in {"Strong Fit", "Good Fit", "Moderate Fit", "Weak Fit", "Poor Fit"}


def test_compute_fit_full_score_when_all_data_present():
    result = scoring.compute_fit(
        candidate_skills=["python", "sql"], candidate_years=5,
        candidate_target_locations=["Riyadh"], candidate_languages={"English": "C1"},
        posting_text="Python and SQL role in Riyadh.", posting_location="Riyadh",
        posting_required_years=3, behavioral_fit_score=80, career_alignment_score=85,
    )
    assert result.partial is False
    assert "behavioral_fit" in result.dimension_scores
    assert "career_alignment" in result.dimension_scores


def test_compute_fit_excludes_on_language_gate_fail():
    result = scoring.compute_fit(
        candidate_skills=["python"], candidate_years=2,
        candidate_target_locations=["Riyadh"], candidate_languages={"English": "B2"},
        posting_text="Python role.", posting_location="Riyadh",
        posting_required_languages={"French": "B1"},
    )
    assert result.total_score is None
    assert result.verdict == "Excluded (gate failed)"


def test_compute_fit_flags_overqualified():
    result = scoring.compute_fit(
        candidate_skills=["python", "sql"], candidate_years=10,
        candidate_target_locations=["Riyadh"], candidate_languages={"English": "B2"},
        posting_text="Entry level Python and SQL role.", posting_location="Riyadh",
        posting_required_years=1, behavioral_fit_score=80, career_alignment_score=70,
    )
    assert any("overqualified" in note for note in result.notes)
