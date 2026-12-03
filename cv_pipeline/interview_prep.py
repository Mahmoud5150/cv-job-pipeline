"""Interview prep pack + mock-interview question generation (lesson
borrowed from the mshowaikhat/ai-job-search Saudi edition's /interview
command: "Builds a stage-specific prep pack and runs a mock interview.")

Stays firmly on the prep/practice side of the line — never drafts or sends
anything to an employer, and never invents a STAR example not already in
the candidate's own profile.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class PrepPack:
    job_title: str
    company: str
    stage: str
    likely_technical_questions: list[str]
    likely_behavioral_questions: list[str]
    relevant_star_examples: list[dict]
    requirement_gaps_to_address: list[str]
    markdown: str = ""


# Templated question stems, keyed by a requirement keyword found in the
# posting text — intentionally generic; a real agent run should still use
# judgment to add posting-specific follow-ups, this is a floor, not a cap.
TECHNICAL_QUESTION_TEMPLATES = {
    "python": "Walk me through a Python project where you had to balance readability against performance.",
    "sql": "Describe a time you optimized a slow SQL query — what was the bottleneck and how did you find it?",
    "machine learning": "Tell me about a model you shipped to production — how did you validate it was ready?",
    "docker": "How do you structure a Dockerized service for local dev vs. production?",
    "api": "Describe an API you designed — what tradeoffs did you make in its contract?",
    "data pipeline": "Walk me through a data pipeline you built — how did you handle failures/retries?",
    "cloud": "Tell me about a time you had to debug a production issue in a cloud environment.",
}

BEHAVIORAL_QUESTION_BANK = [
    "Tell me about a time you disagreed with a technical decision — what did you do?",
    "Describe a project that didn't go as planned. What did you learn?",
    "Tell me about a time you had to learn something quickly to unblock a project.",
    "Describe how you've handled competing priorities with a tight deadline.",
    "Tell me about feedback you received that changed how you work.",
]


def _tokenize(text: str) -> set[str]:
    return {w.lower() for w in re.findall(r"[a-zA-Z0-9+#.]+", text)}


def generate_technical_questions(posting_text: str) -> list[str]:
    tokens = _tokenize(posting_text)
    joined = posting_text.lower()
    out = []
    for keyword, question in TECHNICAL_QUESTION_TEMPLATES.items():
        if keyword in joined or any(k in tokens for k in keyword.split()):
            out.append(question)
    return out


def match_star_examples(star_examples: list[dict], posting_text: str, max_results: int = 3) -> list[dict]:
    """star_examples: [{"title": "...", "situation": "...", "task": "...",
    "action": "...", "result": "..."}] — pulled straight from the
    candidate's own profile, never fabricated. Ranks by keyword overlap
    with the posting text."""
    posting_tokens = _tokenize(posting_text)
    scored = []
    for example in star_examples:
        example_text = " ".join(str(v) for v in example.values())
        overlap = len(_tokenize(example_text) & posting_tokens)
        scored.append((overlap, example))
    scored.sort(key=lambda x: -x[0])
    return [ex for _, ex in scored[:max_results]]


def find_requirement_gaps(profile_keywords: list[str], posting_keywords: list[str]) -> list[str]:
    profile_set = {k.lower() for k in profile_keywords}
    return [kw for kw in posting_keywords if kw.lower() not in profile_set]


def build_prep_pack(
    job_title: str, company: str, posting_text: str, stage: str,
    star_examples: list[dict], profile_keywords: list[str], posting_keywords: list[str],
) -> PrepPack:
    technical = generate_technical_questions(posting_text)
    behavioral = BEHAVIORAL_QUESTION_BANK[:3]
    matched_stars = match_star_examples(star_examples, posting_text)
    gaps = find_requirement_gaps(profile_keywords, posting_keywords)

    lines = [f"# Interview Prep — {job_title} @ {company} ({stage})", ""]
    lines.append("## Likely technical questions")
    lines += [f"- {q}" for q in technical] or ["- (no keyword-templated match — review the posting manually)"]
    lines.append("")
    lines.append("## Likely behavioral questions")
    lines += [f"- {q}" for q in behavioral]
    lines.append("")
    lines.append("## Your strongest STAR examples for this role")
    for ex in matched_stars:
        lines.append(f"- **{ex.get('title', '(untitled)')}**: {ex.get('result', '')}")
    lines.append("")
    lines.append("## Requirement gaps to have an honest answer ready for")
    lines += [f"- {g}" for g in gaps] or ["- None found against the candidate's declared profile keywords."]

    return PrepPack(
        job_title=job_title, company=company, stage=stage,
        likely_technical_questions=technical, likely_behavioral_questions=behavioral,
        relevant_star_examples=matched_stars, requirement_gaps_to_address=gaps,
        markdown="\n".join(lines),
    )
