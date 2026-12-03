"""Heuristic CV -> structured profile.json extraction (closes the gap:
nothing previously turned a CV's raw text into the profile dict every
other module expects).

This is a deterministic, regex/keyword-based extractor — not an LLM. It
gets the mechanical fields (contact info, an experience-years estimate,
a skills list matched against a configurable vocabulary, a languages
section) reliably, and is explicit about what it could NOT confidently
extract (star_examples, target_locations) rather than guessing. An agent
or human should review and fill `needs_review` fields before relying on
the profile for scoring.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(\+?\d[\d\s().-]{7,}\d)")
DATE_RANGE_RE = re.compile(
    r"(?P<start>(19|20)\d{2})\s*[-\u2013\u2014]\s*(?P<end>(19|20)\d{2}|present|current|now)",
    re.IGNORECASE,
)
YEARS_STATEMENT_RE = re.compile(r"(\d+(?:\.\d+)?)\+?\s*years?\s+(?:of\s+)?experience", re.IGNORECASE)

DEFAULT_SKILL_VOCABULARY = [
    "python", "sql", "java", "javascript", "typescript", "c++", "c#", "go", "rust",
    "machine learning", "deep learning", "nlp", "computer vision", "data engineering",
    "docker", "kubernetes", "aws", "gcp", "azure", "api", "rest", "graphql",
    "pandas", "numpy", "pytorch", "tensorflow", "scikit-learn", "airflow", "spark",
    "react", "node.js", "django", "flask", "fastapi", "git", "ci/cd", "linux",
]

# Common synonym groups so "ML" and "machine learning" aren't treated as
# unrelated terms by anything downstream matching skills by exact string.
SKILL_SYNONYMS = {
    "machine learning": ["ml", "machine-learning"],
    "artificial intelligence": ["ai"],
    "natural language processing": ["nlp"],
    "computer vision": ["cv"],
    "continuous integration": ["ci/cd", "ci", "cd"],
    "amazon web services": ["aws"],
    "google cloud platform": ["gcp", "google cloud"],
    "microsoft azure": ["azure"],
}

LANGUAGE_LINE_RE = re.compile(
    r"([A-Za-z]+)\s*[\(:\-]\s*(native|fluent|c2|c1|b2|b1|a2|a1|advanced|intermediate|basic)",
    re.IGNORECASE,
)
LANGUAGE_LEVEL_MAP = {
    "native": "Native", "fluent": "C1", "advanced": "C1", "intermediate": "B1", "basic": "A2",
}


@dataclass
class ExtractedProfile:
    name: str | None
    email: str | None
    phone: str | None
    skills: list[str]
    years_experience: float | None
    languages: dict[str, str]
    needs_review: list[str] = field(default_factory=list)

    def to_profile_dict(self, target_locations: list[str] | None = None,
                         star_examples: list[dict] | None = None) -> dict:
        """Shape expected by scoring.compute_fit / interview_prep. The
        caller supplies target_locations and star_examples explicitly
        (preferences and real accomplishment stories are not reliably
        inferable from CV text alone — see `needs_review`)."""
        return {
            "name": self.name or "Unknown",
            "skills": self.skills,
            "years_experience": self.years_experience if self.years_experience is not None else 0,
            "target_locations": target_locations or [],
            "languages": self.languages,
            "star_examples": star_examples or [],
            "contact": {"email": self.email, "phone": self.phone},
        }


def _first_nonempty_line(text: str) -> str | None:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped
    return None


def extract_skills(text: str, vocabulary: list[str] | None = None) -> list[str]:
    vocab = vocabulary or DEFAULT_SKILL_VOCABULARY
    text_lower = text.lower()
    found = []
    for skill in vocab:
        pattern = re.escape(skill)
        if re.search(rf"(?<![\w-]){pattern}(?![\w-])", text_lower):
            found.append(skill)
            continue
        for synonym in SKILL_SYNONYMS.get(skill, []):
            if re.search(rf"(?<![\w-]){re.escape(synonym)}(?![\w-])", text_lower):
                found.append(skill)
                break
    return found


def estimate_years_experience(text: str, today: date | None = None) -> tuple[float | None, bool]:
    """Returns (years, confident). Prefers an explicit "X years of
    experience" statement; falls back to summing date ranges found in the
    text (a rough, possibly-overlapping-counted estimate — flagged as
    low-confidence)."""
    stated = YEARS_STATEMENT_RE.search(text)
    if stated:
        return float(stated.group(1)), True

    today = today or date.today()
    total_months = 0
    matched_any = False
    for m in DATE_RANGE_RE.finditer(text):
        matched_any = True
        start_year = int(m.group("start"))
        end_raw = m.group("end").lower()
        end_year = today.year if end_raw in ("present", "current", "now") else int(end_raw)
        total_months += max(0, (end_year - start_year) * 12)
    if not matched_any:
        return None, False
    return round(total_months / 12, 1), False


def extract_languages(text: str) -> dict[str, str]:
    languages = {}
    for m in LANGUAGE_LINE_RE.finditer(text):
        lang, level_raw = m.group(1).title(), m.group(2).lower()
        level = LANGUAGE_LEVEL_MAP.get(level_raw, level_raw.upper())
        languages[lang] = level
    return languages


def extract_profile(text: str, skill_vocabulary: list[str] | None = None) -> ExtractedProfile:
    needs_review = []

    email_match = EMAIL_RE.search(text)
    phone_match = PHONE_RE.search(text)
    name = _first_nonempty_line(text)
    if name and (email_match and email_match.group(0) in name):
        # First line was actually the email, not a name line — look at the next one.
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        name = lines[1] if len(lines) > 1 else None

    skills = extract_skills(text, skill_vocabulary)
    if not skills:
        needs_review.append("No skills matched the default vocabulary — pass a custom "
                             "skill_vocabulary or review manually.")

    years, confident = estimate_years_experience(text)
    if years is None:
        needs_review.append("Could not estimate years of experience — no explicit statement "
                             "or parseable date range found.")
    elif not confident:
        needs_review.append(f"Years of experience ({years}) estimated from summed date ranges, "
                             "not an explicit statement — verify manually.")

    languages = extract_languages(text)
    if not languages:
        needs_review.append("No languages section detected — add manually if relevant.")

    needs_review.append("target_locations and star_examples are never inferred from CV text — "
                         "supply them explicitly (preferences interview / real accomplishments).")

    return ExtractedProfile(
        name=name, email=email_match.group(0) if email_match else None,
        phone=phone_match.group(0) if phone_match else None,
        skills=skills, years_experience=years, languages=languages, needs_review=needs_review,
    )
