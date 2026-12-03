"""ATS-compatibility check on a drafted CV (lesson borrowed from the
mshowaikhat/ai-job-search Saudi edition's /apply step: "extracts the PDF's
text layer and checks contact details, reading order and the posting's
keyword coverage. Keywords your profile supports are added. Gaps stay
visible and are never stuffed.")

We check the OUTPUT (would a real ATS parser read this correctly?), not
just the content's truthfulness against the candidate's profile — that's
a separate, already-covered concern (SKILL.md step 12: truthful edits only).
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ATSCheckResult:
    text_extractable: bool
    extracted_text: str
    contact_fields_found: dict[str, bool]
    keyword_coverage: dict[str, bool]  # posting keyword -> found in CV text
    supported_missing_keywords: list[str]  # in profile AND posting, missing from drafted CV text — safe to add
    unsupported_gap_keywords: list[str]  # in posting, NOT in profile at all — a real gap, never invented
    warnings: list[str] = field(default_factory=list)


def extract_pdf_text(path: str | Path) -> str:
    import pypdf  # local import: keep pypdf an optional dependency
    reader = pypdf.PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _tokenize(text: str) -> set[str]:
    return {w.lower() for w in re.findall(r"[a-zA-Z0-9+#.]+", text) if len(w) > 1}


def check_ats_compatibility(
    cv_text_or_path: str,
    contact_fields: dict[str, str],
    posting_keywords: list[str],
    profile_keywords: list[str],
    is_path: bool = False,
) -> ATSCheckResult:
    """contact_fields: {"name": "...", "email": "...", "phone": "..."} —
    values expected to appear verbatim (or close to it) in the extracted
    text. posting_keywords: terms pulled from the job posting.
    profile_keywords: terms the candidate's REAL profile actually supports
    — never expand a keyword into the CV that isn't in this list."""
    warnings: list[str] = []
    if is_path:
        text = extract_pdf_text(cv_text_or_path)
    else:
        text = cv_text_or_path

    text_extractable = len(text.strip()) > 0
    if not text_extractable:
        warnings.append("No extractable text layer — this CV would show as BLANK to an ATS parser "
                         "(likely an image-only/scanned PDF or a non-standard font embedding).")

    text_lower = text.lower()
    contact_found = {field: (value.lower() in text_lower if value else False)
                      for field, value in contact_fields.items()}
    for field, found in contact_found.items():
        if contact_fields.get(field) and not found:
            warnings.append(f"Contact field '{field}' ({contact_fields[field]}) not found in extracted text "
                             "— check it isn't rendered as an image/icon-only line, which ATS parsers skip.")

    cv_tokens = _tokenize(text)
    profile_tokens = {k.lower() for k in profile_keywords}
    coverage = {}
    supported_missing = []
    unsupported_gap = []
    for kw in posting_keywords:
        kw_l = kw.lower()
        found = kw_l in cv_tokens or kw_l in text_lower
        coverage[kw] = found
        if not found:
            if kw_l in profile_tokens:
                supported_missing.append(kw)
            else:
                unsupported_gap.append(kw)

    if unsupported_gap:
        warnings.append(
            f"{len(unsupported_gap)} posting keyword(s) have no support in the candidate's real profile — "
            "these are genuine gaps and must stay visible, never silently added to the CV."
        )

    return ATSCheckResult(
        text_extractable=text_extractable,
        extracted_text=text,
        contact_fields_found=contact_found,
        keyword_coverage=coverage,
        supported_missing_keywords=supported_missing,
        unsupported_gap_keywords=unsupported_gap,
        warnings=warnings,
    )


def diff_cv_changes(original_text: str, tailored_text: str) -> list[str]:
    """A truthful-edit diff for the user to review before a file is
    produced (SKILL.md step 12) — line-level, not a rewrite summary."""
    return list(difflib.unified_diff(
        original_text.splitlines(), tailored_text.splitlines(),
        lineterm="", fromfile="original", tofile="tailored",
    ))
