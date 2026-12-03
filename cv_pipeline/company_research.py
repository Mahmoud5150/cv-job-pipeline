"""Company research (closes the gap: nothing fed the Behavioral Fit /
Career Alignment scoring dimensions that scoring.py deliberately leaves
partial rather than fabricating).

Deterministic part: fetch a company's own public text (about/careers
page) and run keyword-based signal extraction (size/stage, industry,
stated values language). Judgment part: turning those signals plus the
candidate's stated preferences into an actual 0-100 score needs real
reasoning — exposed as a pluggable `llm_call` hook, same pattern as
drafting.py, never fabricated by this module itself.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Optional

LlmCall = Callable[[str], str]

SIZE_SIGNALS = {
    "startup": ["startup", "seed", "series a", "series b", "early-stage", "founding team"],
    "scale-up": ["series c", "series d", "scale-up", "scaling", "hypergrowth"],
    "enterprise": ["fortune 500", "publicly traded", "nasdaq", "nyse", "multinational", "global leader"],
    "government": ["ministry", "authority", "government", "public sector", "ministry of"],
}

VALUES_SIGNALS = {
    "fast-paced": ["fast-paced", "move fast", "ship fast", "high velocity"],
    "structured": ["process-driven", "established processes", "mature organization"],
    "mission-driven": ["mission-driven", "make an impact", "purpose-driven", "social impact"],
    "work-life-balance": ["work-life balance", "flexible hours", "remote-first", "flexible work"],
}


@dataclass
class CompanySignals:
    company_name: str
    size_category: Optional[str]
    values_tags: list[str]
    raw_excerpts: dict[str, list[str]] = field(default_factory=dict)


def _find_signals(text: str, signal_map: dict[str, list[str]]) -> tuple[Optional[str], dict[str, list[str]]]:
    text_lower = text.lower()
    excerpts: dict[str, list[str]] = {}
    for category, keywords in signal_map.items():
        hits = []
        for kw in keywords:
            for m in re.finditer(re.escape(kw), text_lower):
                hits.append(text[max(0, m.start() - 30):m.end() + 30])
        if hits:
            excerpts[category] = hits
    best_category = max(excerpts, key=lambda c: len(excerpts[c])) if excerpts else None
    return best_category, excerpts


def extract_company_signals(company_name: str, about_text: str) -> CompanySignals:
    size_category, size_excerpts = _find_signals(about_text, SIZE_SIGNALS)
    _, values_excerpts = _find_signals(about_text, VALUES_SIGNALS)
    return CompanySignals(
        company_name=company_name, size_category=size_category,
        values_tags=list(values_excerpts.keys()),
        raw_excerpts={**size_excerpts, **values_excerpts},
    )


BEHAVIORAL_FIT_PROMPT_TEMPLATE = """Score how well this company's observed culture signals match the
candidate's stated work-style preferences, 0-100. Base the score ONLY on
the signals and preferences given — if the signals are thin, say so and
score conservatively rather than guessing.

## Company signals for {company_name}
Size category: {size_category}
Values tags found: {values_tags}
Supporting excerpts: {excerpts}

## Candidate's stated work-style preferences
{preferences_text}

Respond with a single integer 0-100 followed by a one-sentence reason."""


def score_behavioral_fit(signals: CompanySignals, preferences_text: str, llm_call: LlmCall) -> str:
    """Returns the LLM's raw response (score + reason) — parsing/trusting
    it as a hard number is left to the caller, same reasoning as
    drafting.py: this module provides the deterministic signal-gathering
    and the prompt, not a fabricated number."""
    prompt = BEHAVIORAL_FIT_PROMPT_TEMPLATE.format(
        company_name=signals.company_name, size_category=signals.size_category or "unknown",
        values_tags=", ".join(signals.values_tags) or "none found",
        excerpts=signals.raw_excerpts, preferences_text=preferences_text,
    )
    return llm_call(prompt)
