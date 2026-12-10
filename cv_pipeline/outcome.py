"""Outcome tracking: records status changes, archives sent materials, and
drafts (never sends) follow-up text (lesson borrowed from the
mshowaikhat/ai-job-search Saudi edition's /outcome command). Stays firmly
on the record-keeping/drafting side — nothing here ever submits or sends
anything; a human sends the follow-up themselves, same as every actual
application in this pipeline.
"""
from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

VALID_STATUSES = ["Not Applied", "Applied", "Interview", "Offer", "Rejected", "Withdrawn"]
# Statuses from which a company can "go quiet" — ghost detection doesn't apply
# once things reach a terminal state (Offer/Rejected/Withdrawn already have
# their own answer; there's nothing left to go quiet on).
_GHOSTABLE_STATUSES = {"Applied", "Interview"}
DEFAULT_GHOST_THRESHOLD_DAYS = 21


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class OutcomeEvent:
    job_id: str
    title: str
    company: str
    status: str
    note: str = ""
    timestamp: str = field(default_factory=now_iso)

    def to_dict(self) -> dict:
        return self.__dict__.copy()

    @classmethod
    def from_dict(cls, d: dict) -> "OutcomeEvent":
        return cls(**d)


class OutcomeTracker:
    def __init__(self, events: Optional[list[OutcomeEvent]] = None):
        self.events: list[OutcomeEvent] = events or []

    @classmethod
    def load(cls, path: str | Path) -> "OutcomeTracker":
        p = Path(path)
        if not p.exists():
            return cls()
        data = json.loads(p.read_text(encoding="utf-8"))
        return cls([OutcomeEvent.from_dict(e) for e in data])

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps([e.to_dict() for e in self.events], indent=2, ensure_ascii=False), encoding="utf-8")

    def log_event(self, job_id: str, title: str, company: str, status: str, note: str = "") -> OutcomeEvent:
        if status not in VALID_STATUSES:
            raise ValueError(f"status must be one of {VALID_STATUSES}, got {status!r}")
        event = OutcomeEvent(job_id=job_id, title=title, company=company, status=status, note=note)
        self.events.append(event)
        return event

    def history_for(self, job_id: str) -> list[OutcomeEvent]:
        return [e for e in self.events if e.job_id == job_id]

    def current_status(self, job_id: str) -> Optional[str]:
        history = self.history_for(job_id)
        return history[-1].status if history else None

    def days_since_applied(self, job_id: str) -> Optional[int]:
        for e in self.history_for(job_id):
            if e.status == "Applied":
                applied = datetime.fromisoformat(e.timestamp)
                return (datetime.now(timezone.utc) - applied).days
        return None

    def days_since_last_event(self, job_id: str) -> Optional[int]:
        history = self.history_for(job_id)
        if not history:
            return None
        last = datetime.fromisoformat(history[-1].timestamp)
        return (datetime.now(timezone.utc) - last).days

    def all_job_ids(self) -> list[str]:
        seen: list[str] = []
        for e in self.events:
            if e.job_id not in seen:
                seen.append(e.job_id)
        return seen

    def is_ghosted(self, job_id: str, threshold_days: int = DEFAULT_GHOST_THRESHOLD_DAYS) -> bool:
        """A company "ghosted" the candidate: no reply/status change for
        threshold_days+ after an Applied/Interview event, and nothing
        terminal (Offer/Rejected/Withdrawn) has happened since — lesson
        from reviewing a sibling project's own ghost-detection rule (same
        21-day default, user-adjustable). This is advisory, informational
        only: it never triggers a follow-up send, just surfaces the
        company in its own "gone quiet" list, kept separate from the
        action queue, because the next move (a follow-up) is the
        candidate's choice, not an obligation with a deadline."""
        status = self.current_status(job_id)
        if status not in _GHOSTABLE_STATUSES:
            return False
        days = self.days_since_last_event(job_id)
        return days is not None and days >= threshold_days

    def ghosted_jobs(self, threshold_days: int = DEFAULT_GHOST_THRESHOLD_DAYS) -> list[dict]:
        """All currently-ghosted jobs, each with how long they've been
        quiet — for a dashboard's own "Ghosted" section, never mixed into
        a follow-up action queue."""
        result = []
        for job_id in self.all_job_ids():
            if self.is_ghosted(job_id, threshold_days=threshold_days):
                history = self.history_for(job_id)
                last = history[-1]
                result.append({
                    "job_id": job_id, "title": last.title, "company": last.company,
                    "status": last.status, "days_quiet": self.days_since_last_event(job_id),
                })
        return result


def archive_materials(job_id: str, files: list[str | Path], archive_dir: str | Path) -> Path:
    """Copies the CV/cover-letter files actually sent into
    archive_dir/<job_id>/ so what-was-sent stays recoverable later."""
    dest = Path(archive_dir) / job_id
    dest.mkdir(parents=True, exist_ok=True)
    for f in files:
        shutil.copy2(f, dest / Path(f).name)
    return dest


FOLLOWUP_TEMPLATE = """Subject: Following up — {title} application

Hi{greeting},

I wanted to follow up on my application for the {title} role at {company}, submitted on {applied_date}. \
I remain very interested in the position and would welcome the chance to discuss how my background fits \
the team's needs.

Please let me know if there's any additional information I can provide.

Best regards,
{candidate_name}
"""


def draft_followup(job_title: str, company: str, applied_date: str, candidate_name: str,
                    contact_first_name: Optional[str] = None) -> str:
    """Returns drafted text only — NEVER sends anything. The human decides
    whether/when to send it, same as every application in this pipeline."""
    greeting = f" {contact_first_name}" if contact_first_name else " there"
    return FOLLOWUP_TEMPLATE.format(
        title=job_title, company=company, applied_date=applied_date,
        candidate_name=candidate_name, greeting=greeting,
    )
