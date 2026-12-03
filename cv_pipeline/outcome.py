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
