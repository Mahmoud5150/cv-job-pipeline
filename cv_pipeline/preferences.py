"""'Learned from you' preference-rule engine (lesson borrowed from the
mshowaikhat/ai-job-search Saudi edition, section 'What this edition is':
when you remove a job, you can say why; when several removals share a
reason, Preferences proposes a rule. Nothing is set aside until you
accept it — a proposal is never auto-applied.

This closes the loop our own exclusion-reason tagging (a one-shot,
after-the-fact categorization) didn't: it watches for a PATTERN across
removals and turns it into a reusable, user-approved filter instead of
re-tagging each new batch from scratch forever.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class RemovalEvent:
    job_id: str
    title: str
    company: str
    reason_tag: str  # e.g. "Seniority Mismatch", "Stack Mismatch", "Wrong City"
    reason_text: str = ""
    matched_attribute: Optional[tuple[str, str]] = None  # (attribute_name, value), e.g. ("company", "Acme")
    timestamp: str = field(default_factory=now_iso)

    def to_dict(self) -> dict:
        d = self.__dict__.copy()
        if d["matched_attribute"] is not None:
            d["matched_attribute"] = list(d["matched_attribute"])
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "RemovalEvent":
        d = d.copy()
        if d.get("matched_attribute"):
            d["matched_attribute"] = tuple(d["matched_attribute"])
        return cls(**d)


@dataclass
class ProposedRule:
    rule_id: str
    reason_tag: str
    match_attribute: str
    match_value: str
    supporting_count: int
    status: str = "proposed"  # proposed | accepted | rejected

    def to_dict(self) -> dict:
        return self.__dict__.copy()

    @classmethod
    def from_dict(cls, d: dict) -> "ProposedRule":
        return cls(**d)


class PreferenceStore:
    def __init__(self, removals: Optional[list[RemovalEvent]] = None,
                 rules: Optional[list[ProposedRule]] = None):
        self.removals: list[RemovalEvent] = removals or []
        self.rules: list[ProposedRule] = rules or []

    @classmethod
    def load(cls, path: str | Path) -> "PreferenceStore":
        p = Path(path)
        if not p.exists():
            return cls()
        data = json.loads(p.read_text(encoding="utf-8"))
        return cls(
            removals=[RemovalEvent.from_dict(r) for r in data.get("removals", [])],
            rules=[ProposedRule.from_dict(r) for r in data.get("rules", [])],
        )

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({
            "removals": [r.to_dict() for r in self.removals],
            "rules": [r.to_dict() for r in self.rules],
        }, indent=2, ensure_ascii=False), encoding="utf-8")

    def add_removal(self, job_id: str, title: str, company: str, reason_tag: str,
                     reason_text: str = "", matched_attribute: Optional[tuple[str, str]] = None) -> None:
        self.removals.append(RemovalEvent(
            job_id=job_id, title=title, company=company, reason_tag=reason_tag,
            reason_text=reason_text, matched_attribute=matched_attribute,
        ))

    def propose_rules(self, threshold: int = 3) -> list[ProposedRule]:
        """Scan removals for a reason_tag + matched_attribute combination
        shared by at least `threshold` removals, and propose a rule for
        each new pattern found (skipping ones already proposed/decided).
        Returns only the NEWLY proposed rules from this call."""
        existing_keys = {(r.reason_tag, r.match_attribute, r.match_value) for r in self.rules}
        counter: Counter[tuple[str, str, str]] = Counter()
        for removal in self.removals:
            if removal.matched_attribute is None:
                continue
            attr, value = removal.matched_attribute
            counter[(removal.reason_tag, attr, value)] += 1

        new_rules = []
        for (reason_tag, attr, value), count in counter.items():
            key = (reason_tag, attr, value)
            if count >= threshold and key not in existing_keys:
                rule = ProposedRule(
                    rule_id=f"{reason_tag}:{attr}:{value}".replace(" ", "_"),
                    reason_tag=reason_tag, match_attribute=attr, match_value=value,
                    supporting_count=count, status="proposed",
                )
                self.rules.append(rule)
                new_rules.append(rule)
        return new_rules

    def decide(self, rule_id: str, accept: bool) -> None:
        """Explicit human decision — a proposal is NEVER auto-applied."""
        for rule in self.rules:
            if rule.rule_id == rule_id:
                rule.status = "accepted" if accept else "rejected"
                return
        raise KeyError(f"No proposed rule with id {rule_id!r}")

    def accepted_rules(self) -> list[ProposedRule]:
        return [r for r in self.rules if r.status == "accepted"]

    def apply_accepted_rules(self, postings: list[dict]) -> tuple[list[dict], list[dict]]:
        """postings: [{"title", "company", ...}]. Returns (kept, auto_excluded).
        Only rules the user has explicitly accepted are ever applied here."""
        accepted = self.accepted_rules()
        kept, excluded = [], []
        for posting in postings:
            matched_rule = None
            for rule in accepted:
                value = str(posting.get(rule.match_attribute, "")).lower()
                if rule.match_value.lower() in value:
                    matched_rule = rule
                    break
            if matched_rule:
                posting = {**posting, "auto_excluded_by_rule": matched_rule.rule_id}
                excluded.append(posting)
            else:
                kept.append(posting)
        return kept, excluded
