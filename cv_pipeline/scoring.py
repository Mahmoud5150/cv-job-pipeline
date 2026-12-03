"""Weighted fit-scoring rubric (references/rank-scoring-framework.md,
implemented as real code instead of prose for an agent to approximate).

Technical Skills and Experience Match are computed from real data (profile
skills/years vs. posting text/requirement). Behavioral Fit and Career
Alignment need data a plain CV import never produces (a behavioral
interview or stated career-goals pass) — this module NEVER fabricates
those two; when they're missing, it returns a partial score renormalized
over just the dimensions with real evidence, labeled as partial.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

WEIGHTS = {
    "technical_skills": 0.30,
    "experience_match": 0.25,
    "behavioral_fit": 0.15,
    "career_alignment": 0.30,
}

VERDICT_BANDS = [
    (75, "Strong Fit"),
    (60, "Good Fit"),
    (45, "Moderate Fit"),
    (30, "Weak Fit"),
    (0, "Poor Fit"),
]


@dataclass
class GateResult:
    status: str  # "PASS" | "FAIL" | "FLAG"
    reason: str = ""


@dataclass
class FitResult:
    gates: dict
    dimension_scores: dict
    partial: bool
    total_score: Optional[float]
    verdict: Optional[str]
    notes: list = field(default_factory=list)


def _tokenize(text: str) -> set[str]:
    return {w.lower() for w in re.findall(r"[a-zA-Z0-9+#.]+", text) if len(w) > 1}


# Common synonym groups so a skill like "machine learning" still matches
# a posting that only says "ML", without needing an LLM call for every
# comparison. Mirrors profile_extract.SKILL_SYNONYMS so a profile built
# by either module benefits from the same expansion.
SKILL_SYNONYMS: dict[str, list[str]] = {
    "machine learning": ["ml"],
    "artificial intelligence": ["ai"],
    "natural language processing": ["nlp"],
    "computer vision": ["cv"],
    "continuous integration": ["ci/cd", "ci", "cd"],
    "amazon web services": ["aws"],
    "google cloud platform": ["gcp", "google cloud"],
    "microsoft azure": ["azure"],
}


def skill_present(skill: str, posting_text: str, posting_tokens: Optional[set[str]] = None) -> bool:
    tokens = posting_tokens if posting_tokens is not None else _tokenize(posting_text)
    skill_l = skill.lower()
    if skill_l in tokens or skill_l in posting_text.lower():
        return True
    for synonym in SKILL_SYNONYMS.get(skill_l, []):
        if synonym in tokens or synonym in posting_text.lower():
            return True
    return False


def location_gate(candidate_target_locations: list[str], posting_location: str,
                   remote_eligible_countries: Optional[list[str]] = None) -> GateResult:
    """FAIL only a posting confirmed outside the candidate's range with no
    option in it at all. Anything merely ambiguous/unconfirmed stays FLAGged,
    never silently dropped — benefit of the doubt per the skill's rule."""
    if not posting_location:
        return GateResult("FLAG", "No location stated on the posting")
    loc = posting_location.lower()
    targets = [t.lower() for t in candidate_target_locations]
    if any(t in loc for t in targets):
        return GateResult("PASS", "Matches a target location")
    if "remote" in loc:
        if remote_eligible_countries and not any(
            c.lower() in loc for c in remote_eligible_countries
        ):
            return GateResult("FLAG", "Remote but eligibility unconfirmed for candidate's country")
        return GateResult("PASS", "Remote-eligible")
    # Looks like a different, unrelated location with nothing matching —
    # still FLAG rather than FAIL unless the caller affirms it's a true
    # mismatch (e.g. via an explicit allowlist check upstream).
    return GateResult("FLAG", f"Posting location '{posting_location}' not in target list — verify")


def language_gate(candidate_languages: dict[str, str], posting_required: dict[str, str]) -> GateResult:
    """candidate_languages / posting_required: {"English": "B2", ...}.
    Not on the candidate's list at all -> FAIL. On the list but the posting's
    bar reads higher -> FLAG. At or below declared level -> PASS."""
    level_rank = {"a1": 1, "a2": 2, "b1": 3, "b2": 4, "c1": 5, "c2": 6, "native": 7}

    def rank(level: str) -> int:
        return level_rank.get(level.strip().lower(), 0)

    for lang, required_level in posting_required.items():
        candidate_level = candidate_languages.get(lang) or candidate_languages.get(lang.title())
        if candidate_level is None:
            return GateResult("FAIL", f"{lang} required, not in candidate's declared languages")
        if rank(required_level) > rank(candidate_level):
            return GateResult("FLAG", f"{lang} bar is {required_level}, candidate declared {candidate_level}")
    return GateResult("PASS", "All stated language requirements met")


def technical_skills_score(candidate_skills: list[str], posting_text: str,
                            scorer: Optional[callable] = None) -> float:
    """Keyword-overlap heuristic (0-100), synonym-aware (ML <-> machine
    learning, etc. via SKILL_SYNONYMS). Pass `scorer` (signature:
    (candidate_skills, posting_text) -> float) to override with a
    semantic/LLM-based scorer — this stays the default, not the only
    option, per SKILL.md step 10's note that a real agent run should
    treat this as a starting estimate on ambiguous cases."""
    if scorer is not None:
        return scorer(candidate_skills, posting_text)
    if not candidate_skills:
        return 0.0
    posting_tokens = _tokenize(posting_text)
    hits = sum(1 for s in candidate_skills if skill_present(s, posting_text, posting_tokens))
    return round(100.0 * hits / len(candidate_skills), 1)


def experience_match_score(candidate_years: float, required_years: Optional[float]) -> float:
    """0-100. No stated requirement -> treat as an open/entry-level posting
    (neutral-positive, 70), not a penalty for missing data."""
    if required_years is None:
        return 70.0
    if candidate_years >= required_years:
        # Comfortably over the bar scores high but not automatically 100 —
        # being wildly over-qualified is itself a signal, flagged separately.
        return 90.0
    if required_years - candidate_years <= 1:
        return 55.0
    return max(0.0, 30.0 - (required_years - candidate_years) * 5)


def compute_fit(
    *,
    candidate_skills: list[str],
    candidate_years: float,
    candidate_target_locations: list[str],
    candidate_languages: dict[str, str],
    posting_text: str,
    posting_location: str,
    posting_required_years: Optional[float] = None,
    posting_required_languages: Optional[dict[str, str]] = None,
    behavioral_fit_score: Optional[float] = None,
    career_alignment_score: Optional[float] = None,
    remote_eligible_countries: Optional[list[str]] = None,
    technical_skills_scorer: Optional[callable] = None,
) -> FitResult:
    gates = {
        "location": location_gate(candidate_target_locations, posting_location, remote_eligible_countries),
        "language": language_gate(candidate_languages, posting_required_languages or {}),
    }
    notes = []
    if gates["location"].status == "FAIL" or gates["language"].status == "FAIL":
        return FitResult(gates=gates, dimension_scores={}, partial=False,
                          total_score=None, verdict="Excluded (gate failed)", notes=notes)

    tech = technical_skills_score(candidate_skills, posting_text, scorer=technical_skills_scorer)
    exp = experience_match_score(candidate_years, posting_required_years)
    dims = {"technical_skills": tech, "experience_match": exp}

    have_behavioral = behavioral_fit_score is not None
    have_career = career_alignment_score is not None
    if have_behavioral:
        dims["behavioral_fit"] = behavioral_fit_score
    if have_career:
        dims["career_alignment"] = career_alignment_score

    partial = not (have_behavioral and have_career)
    if partial:
        used_weight = WEIGHTS["technical_skills"] + WEIGHTS["experience_match"]
        total = (tech * WEIGHTS["technical_skills"] + exp * WEIGHTS["experience_match"]) / used_weight
        notes.append("Partial score: no behavioral-interview or career-goals data gathered yet "
                     "(Behavioral Fit / Career Alignment omitted, not fabricated).")
    else:
        total = sum(dims[k] * WEIGHTS[k] for k in WEIGHTS)

    total = round(total, 1)
    verdict = next(label for threshold, label in VERDICT_BANDS if total >= threshold)
    if gates["location"].status == "FLAG":
        notes.append(f"Location flagged: {gates['location'].reason}")
    if gates["language"].status == "FLAG":
        notes.append(f"Language flagged: {gates['language'].reason}")
    if posting_required_years is not None and candidate_years - posting_required_years >= 5:
        notes.append("Candidate is well over the stated experience bar — "
                      "flag as possibly overqualified/below their level, not just a high score.")

    return FitResult(gates=gates, dimension_scores=dims, partial=partial,
                      total_score=total, verdict=verdict, notes=notes)
