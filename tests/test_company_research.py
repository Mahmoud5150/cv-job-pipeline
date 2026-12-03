from cv_pipeline import company_research


def test_extract_company_signals_detects_startup():
    text = "We are an early-stage startup that just closed our Series A funding round."
    signals = company_research.extract_company_signals("Acme", text)
    assert signals.size_category == "startup"


def test_extract_company_signals_detects_enterprise():
    text = "Acme is a publicly traded, multinational Fortune 500 company."
    signals = company_research.extract_company_signals("Acme", text)
    assert signals.size_category == "enterprise"


def test_extract_company_signals_detects_values_tags():
    text = "We are a mission-driven company that offers flexible hours and remote-first work."
    signals = company_research.extract_company_signals("Acme", text)
    assert "mission-driven" in signals.values_tags
    assert "work-life-balance" in signals.values_tags


def test_extract_company_signals_handles_no_signals():
    signals = company_research.extract_company_signals("Acme", "Nothing relevant here.")
    assert signals.size_category is None
    assert signals.values_tags == []


def test_score_behavioral_fit_calls_llm_with_signals():
    text = "An early-stage startup, fast-paced environment."
    signals = company_research.extract_company_signals("Acme", text)

    captured = {}

    def fake_llm(prompt: str) -> str:
        captured["prompt"] = prompt
        return "72 - reasonable alignment with a fast-paced preference"

    result = company_research.score_behavioral_fit(signals, "I prefer a fast-paced environment.", fake_llm)
    assert "72" in result
    assert "Acme" in captured["prompt"]
