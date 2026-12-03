from cv_pipeline import drafting


def test_check_grounding_flags_unsupported_term():
    draft = "I have extensive experience with Quantum Blockchain Synthesis."
    violations = drafting.check_grounding(draft, profile_keywords=["python", "sql"])
    assert len(violations) == 1
    assert "Quantum Blockchain Synthesis" in violations[0].claim_snippet


def test_check_grounding_allows_supported_term():
    draft = "I have experience with Python Programming and SQL Databases."
    violations = drafting.check_grounding(
        draft, profile_keywords=["python", "programming", "sql", "databases"]
    )
    assert violations == []


def test_check_grounding_respects_allowlist():
    draft = "I worked at Acme Corp as an engineer."
    violations = drafting.check_grounding(draft, profile_keywords=["engineer"], allowed_extra_words={"acme corp"})
    assert violations == []


def test_draft_and_review_calls_llm_twice_and_checks_grounding():
    calls = []

    def fake_llm(prompt: str) -> str:
        calls.append(prompt)
        if "STRICT RULE: use ONLY facts" in prompt:
            return "Experienced Python Engineer with Quantum Blockchain Synthesis skills."
        return "The Quantum Blockchain Synthesis claim is not supported by the profile."

    result = drafting.draft_and_review(
        profile_text="Python engineer.", posting_text="We need a Python engineer.",
        profile_keywords=["python", "engineer"], llm_call=fake_llm,
    )
    assert len(calls) == 2
    assert result.is_grounded is False
    assert len(result.grounding_violations) == 1
    assert "not supported" in result.review_notes


def test_draft_and_review_grounded_when_clean():
    def fake_llm(prompt: str) -> str:
        return "Experienced Python engineer." if "STRICT RULE" in prompt else "Looks good."

    result = drafting.draft_and_review(
        profile_text="Python engineer.", posting_text="We need a Python engineer.",
        profile_keywords=["python", "engineer"], llm_call=fake_llm,
    )
    assert result.is_grounded is True
    assert result.grounding_violations == []


def test_draft_cover_letter_calls_llm():
    def fake_llm(prompt: str) -> str:
        assert "cover letter" in prompt.lower()
        return "Dear hiring manager, ..."

    text = drafting.draft_cover_letter("Python engineer.", "We need a Python engineer.", fake_llm)
    assert text == "Dear hiring manager, ..."
