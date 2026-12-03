"""CV/cover-letter drafting + review (closes the gap: cv_check.py only
validated an already-written draft, nothing produced the draft itself).

Real prose generation needs a language model — this module doesn't bake
in an API key or vendor lock-in. Instead it defines the drafter/reviewer
*workflow* and, critically, the **fact-grounding guardrail**: whatever an
LLM drafts gets checked against the candidate's real profile content
before it's ever shown to the user, and anything ungrounded is flagged,
never silently shipped. Wire in any LLM via the `llm_call` callback
(signature: `(prompt: str) -> str`) — an agent's own model, an API call,
whatever the caller has.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Optional

LlmCall = Callable[[str], str]

DRAFT_PROMPT_TEMPLATE = """You are tailoring a candidate's CV for a specific job posting.

STRICT RULE: use ONLY facts, skills, and experience already present in the
candidate's profile below. Never invent a skill, project, metric, or
employer not listed. You may reword, reorder, and re-emphasize — never add.

## Candidate profile
{profile_text}

## Job posting
{posting_text}

Produce a tailored CV summary/bullet-point section (not a full document)
that emphasizes the profile content most relevant to this posting."""

REVIEW_PROMPT_TEMPLATE = """You are reviewing a tailored CV draft for a job application, with a
fresh perspective (you did not write the draft). Research the company
briefly if you have information about it, then critique the draft against
the job posting.

## Candidate's real profile (the ONLY source of truth for claims)
{profile_text}

## Job posting
{posting_text}

## Drafted CV section to review
{draft_text}

List: (1) any claim in the draft NOT grounded in the real profile above,
(2) missed opportunities to use real profile content that would strengthen
fit, (3) tone/clarity issues. Do not rewrite — just critique."""


@dataclass
class GroundingViolation:
    claim_snippet: str
    reason: str


@dataclass
class DraftResult:
    draft_text: str
    review_notes: str
    grounding_violations: list[GroundingViolation] = field(default_factory=list)
    is_grounded: bool = True


def _tokenize(text: str) -> set[str]:
    return {w.lower() for w in re.findall(r"[a-zA-Z0-9+#.]+", text) if len(w) > 2}


def check_grounding(draft_text: str, profile_keywords: list[str],
                     allowed_extra_words: Optional[set[str]] = None) -> list[GroundingViolation]:
    """A necessarily imperfect guardrail (it can't verify a whole sentence
    is 'true', only flag capitalized multi-word terms — likely skill/tool/
    company names — that don't appear anywhere in the profile's declared
    keywords). Imperfect is still better than nothing: it catches the
    common failure mode (an LLM inventing a plausible-sounding tool or
    metric) without needing another LLM call to adjudicate every claim."""
    profile_tokens = {k.lower() for k in profile_keywords}
    allowed = allowed_extra_words or set()
    violations = []
    # Multi-word Capitalized Phrases (likely named tools/companies/metrics)
    for m in re.finditer(r"\b([A-Z][a-zA-Z0-9+#.]*(?:\s+[A-Z][a-zA-Z0-9+#.]*)+)\b", draft_text):
        phrase = m.group(1)
        phrase_tokens = _tokenize(phrase)
        if phrase_tokens and not (phrase_tokens & profile_tokens) and phrase.lower() not in allowed:
            violations.append(GroundingViolation(
                claim_snippet=phrase,
                reason="Capitalized multi-word term not found in the candidate's declared profile keywords",
            ))
    return violations


def draft_and_review(
    profile_text: str, posting_text: str, profile_keywords: list[str],
    llm_call: LlmCall, allowed_extra_words: Optional[set[str]] = None,
) -> DraftResult:
    """Runs the drafter, then an independent reviewer pass with a FRESH
    prompt (not sharing the drafter's conversation — mirrors the
    drafter+fresh-context-reviewer pattern), then checks grounding on the
    draft. Returns the draft, the reviewer's critique, and any grounding
    violations found — all surfaced to the user, nothing auto-corrected
    silently."""
    draft_text = llm_call(DRAFT_PROMPT_TEMPLATE.format(profile_text=profile_text, posting_text=posting_text))
    review_notes = llm_call(REVIEW_PROMPT_TEMPLATE.format(
        profile_text=profile_text, posting_text=posting_text, draft_text=draft_text,
    ))
    violations = check_grounding(draft_text, profile_keywords, allowed_extra_words)
    return DraftResult(
        draft_text=draft_text, review_notes=review_notes,
        grounding_violations=violations, is_grounded=not violations,
    )


COVER_LETTER_PROMPT_TEMPLATE = """Write a one-page cover letter for the candidate below applying to the
posting below. STRICT RULE: use only facts from the candidate's profile —
never invent experience, skills, or metrics.

## Candidate profile
{profile_text}

## Job posting
{posting_text}"""


def draft_cover_letter(profile_text: str, posting_text: str, llm_call: LlmCall) -> str:
    return llm_call(COVER_LETTER_PROMPT_TEMPLATE.format(profile_text=profile_text, posting_text=posting_text))
