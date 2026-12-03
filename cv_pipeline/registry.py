"""Persistent job registry (references/sourcing-expansions.md section 1):
turns "pull the whole board" from a one-off trick into a compounding
advantage across runs — each re-poll diffs against what was seen before
instead of re-scoring/re-reporting everything from scratch.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


def canonical_id(ats_name: str, company_slug: str, job_id: str) -> str:
    """Stable across re-polls even when title/human-facing URL changes."""
    return f"{ats_name}:{company_slug}:{job_id}"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class RegistryEntry:
    canonical_id: str
    title: str
    company: str
    location: str = ""
    url: str = ""
    score: Optional[float] = None
    status: str = "new"  # new | unchanged | changed | closed
    first_seen: str = field(default_factory=now_iso)
    last_seen: str = field(default_factory=now_iso)

    def to_dict(self) -> dict:
        return self.__dict__.copy()

    @classmethod
    def from_dict(cls, d: dict) -> "RegistryEntry":
        return cls(**d)


class JobRegistry:
    def __init__(self, entries: Optional[dict[str, RegistryEntry]] = None):
        self.entries: dict[str, RegistryEntry] = entries or {}

    @classmethod
    def load(cls, path: str | Path) -> "JobRegistry":
        p = Path(path)
        if not p.exists():
            return cls()
        data = json.loads(p.read_text(encoding="utf-8"))
        return cls({k: RegistryEntry.from_dict(v) for k, v in data.items()})

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps({k: v.to_dict() for k, v in self.entries.items()}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def poll(self, fresh_items: list[dict]) -> dict:
        """fresh_items: [{"canonical_id", "title", "company", "location",
        "url", "score"}, ...] from a fresh source re-poll (e.g. one ATS
        board's current job list). Returns a diff: new / changed / closed /
        unchanged, and updates the registry in place (call .save() after)."""
        seen_ids = {item["canonical_id"] for item in fresh_items}
        diff = {"new": [], "changed": [], "closed": [], "unchanged": []}

        for item in fresh_items:
            cid = item["canonical_id"]
            existing = self.entries.get(cid)
            if existing is None:
                entry = RegistryEntry(
                    canonical_id=cid, title=item["title"], company=item["company"],
                    location=item.get("location", ""), url=item.get("url", ""),
                    score=item.get("score"), status="new",
                )
                self.entries[cid] = entry
                diff["new"].append(entry.to_dict())
            else:
                changed = existing.title != item["title"] or existing.score != item.get("score")
                existing.last_seen = now_iso()
                existing.title = item["title"]
                existing.url = item.get("url", existing.url)
                if item.get("score") is not None:
                    existing.score = item["score"]
                if changed:
                    existing.status = "changed"
                    diff["changed"].append(existing.to_dict())
                else:
                    existing.status = "unchanged"
                    diff["unchanged"].append(existing.to_dict())

        # Anything in the registry for this source but missing from the
        # fresh poll is a confirmed close (ATS board re-poll is the
        # authoritative close-at-source signal — SKILL.md step 9d).
        for cid, entry in self.entries.items():
            if cid not in seen_ids and entry.status != "closed":
                entry.status = "closed"
                diff["closed"].append(entry.to_dict())

        return diff

    def repost_check(self, canonical_id_value: str, title: str) -> Optional[str]:
        """A job reappearing with a NEW id but near-identical title after
        being marked closed under its old id is a repost — flag it
        explicitly rather than presenting it as a plain fresh find."""
        for cid, entry in self.entries.items():
            if entry.status == "closed" and entry.title.strip().lower() == title.strip().lower() and cid != canonical_id_value:
                return f"Reposted — was closed under {cid} on {entry.last_seen}, now live again under {canonical_id_value}"
        return None


def normalize_pair(title: str, company: str) -> tuple[str, str]:
    return title.lower().strip(), company.lower().strip()


def dedupe_against_existing(new_items: list[dict], existing_pairs: set[tuple[str, str]]) -> tuple[list[dict], list[dict]]:
    """Catches exact re-finds a date filter alone misses — the same posting
    re-surfacing under a slightly later timestamp or a different search
    term in the same session. Returns (kept, dropped_as_duplicate)."""
    kept, dropped = [], []
    for item in new_items:
        pair = normalize_pair(item["title"], item["company"])
        if pair in existing_pairs:
            dropped.append(item)
        else:
            kept.append(item)
            existing_pairs.add(pair)
    return kept, dropped
