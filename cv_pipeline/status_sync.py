"""Status-update inference from already-fetched text (closes the Gmail-
sync / Notion-sync gap honestly). This module does NOT call Gmail's or
Notion's APIs — that needs the user's own OAuth credentials, which can't
be set up or tested from inside this repo. What it DOES provide is the
part that's actually ours to build: given an email's raw text (however
the caller fetched it — Gmail API, IMAP, a pasted message, anything),
infer which outcome status it implies, so the caller only has to wire up
their own fetch and call outcome.OutcomeTracker.log_event with the result.

Example wiring (left to the caller, not implemented here):
    messages = gmail_api.fetch_recent_messages(...)   # caller's own OAuth
    for msg in messages:
        update = infer_status_update(msg["subject"], msg["body"])
        if update:
            tracker.log_event(job_id, title, company, update.status, note=update.evidence)
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

STATUS_PATTERNS: list[tuple[str, list[str]]] = [
    ("Rejected", [
        r"unfortunately", r"not (?:moving|move) forward", r"decided not to proceed",
        r"other candidates?", r"will not be (?:moving|proceeding)", r"regret to inform",
    ]),
    ("Offer", [
        r"pleased to offer", r"job offer", r"offer letter", r"excited to extend an offer",
        r"congratulations.*offer",
    ]),
    ("Interview", [
        r"schedule an interview", r"interview invitation", r"would like to invite you",
        r"next steps? .*interview", r"technical (?:screen|assessment|interview)",
    ]),
    ("Applied", [
        r"application received", r"thank you for applying", r"we have received your application",
        r"your application (?:to|for)",
    ]),
]


@dataclass
class StatusUpdate:
    status: str
    evidence: str
    confidence: str  # "high" | "medium"


def infer_status_update(subject: str, body: str) -> Optional[StatusUpdate]:
    """Regex-heuristic only, deliberately conservative: returns None
    (no update) rather than guessing when nothing matches, and always
    carries the matched evidence snippet so a human can sanity-check it
    before it's logged as fact."""
    combined = f"{subject}\n{body}"
    combined_lower = combined.lower()
    for status, patterns in STATUS_PATTERNS:
        for pattern in patterns:
            m = re.search(pattern, combined_lower)
            if m:
                evidence = combined[max(0, m.start() - 40):m.end() + 40].strip()
                confidence = "high" if status in ("Rejected", "Offer") else "medium"
                return StatusUpdate(status=status, evidence=evidence, confidence=confidence)
    return None


def infer_updates_for_batch(messages: list[dict]) -> list[dict]:
    """messages: [{"id", "subject", "body", "job_id" (optional, caller-
    matched)}]. Returns only the messages where an update was inferred,
    each with the StatusUpdate attached — never auto-applies to an
    OutcomeTracker, the caller decides that."""
    results = []
    for msg in messages:
        update = infer_status_update(msg.get("subject", ""), msg.get("body", ""))
        if update:
            results.append({**msg, "inferred_status": update.status,
                             "evidence": update.evidence, "confidence": update.confidence})
    return results
