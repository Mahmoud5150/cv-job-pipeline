"""Full-pipeline orchestration (closes the gap: every stage existed as a
separate piece, nothing chained source -> dedupe -> integrity -> score ->
preference-rules -> tracker into one run).

Sources here only; `job_boards.py`'s RemoteOK/Himalayas/HN-who-is-hiring
functions are multi-employer aggregators with no per-company slug, so
they don't fit this module's (ats_name, slug) shape — call them
separately and feed their results in alongside this module's output
(both land in the same scored-rows shape, see `_score_and_format`-style
usage in the CLI/tests)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from . import ats_clients, integrity, scoring
from .preferences import PreferenceStore
from .registry import JobRegistry, canonical_id, dedupe_against_existing
from .tracker import build_tracker, company_watch_from_rows

ATS_FETCHERS = {
    "greenhouse": ats_clients.greenhouse_jobs,
    "lever": ats_clients.lever_jobs,
    "ashby": ats_clients.ashby_jobs,
    "workable": ats_clients.workable_jobs,
    "recruitee": ats_clients.recruitee_jobs,
    "teamtailor": ats_clients.teamtailor_jobs_rss,
    "breezy": ats_clients.breezy_jobs,
    "personio": ats_clients.personio_jobs,
    "rippling": ats_clients.rippling_jobs,
    "pinpoint": ats_clients.pinpoint_jobs,
    "bamboohr": ats_clients.bamboohr_jobs,
}


@dataclass
class PipelineRunResult:
    sourced_count: int
    new_count: int
    duplicate_count: int
    active_rows: list[dict]
    observation_rows: list[dict]
    auto_excluded_rows: list[dict]
    integrity_flags: list[dict] = field(default_factory=list)
    tracker_path: Optional[str] = None


def source_known_companies(ats_companies: list[tuple[str, str]]) -> list[dict]:
    """ats_companies: [(ats_name, slug), ...]. Fetches every known
    company's board and returns a flat list of job dicts. A failure on
    one company is logged into the item itself, not raised, so one bad
    slug doesn't kill the whole run."""
    out = []
    for ats_name, slug in ats_companies:
        fetcher = ATS_FETCHERS.get(ats_name)
        if fetcher is None:
            out.append({"error": f"Unknown ATS '{ats_name}'", "company": slug})
            continue
        try:
            out.extend(fetcher(slug))
        except Exception as exc:  # network/parsing errors shouldn't kill the run
            out.append({"error": str(exc), "company": slug, "ats": ats_name})
    return out


def run_pipeline(
    *,
    ats_companies: list[tuple[str, str]],
    profile: dict,
    candidate_name: str,
    registry_path: str | Path,
    preferences_path: str | Path,
    tracker_output_path: Optional[str | Path] = None,
    existing_pairs: Optional[set[tuple[str, str]]] = None,
) -> PipelineRunResult:
    """One call does: source -> registry diff -> dedupe against prior
    rounds -> integrity/scam check -> score -> apply accepted preference
    rules -> split active/observation -> (optionally) build the tracker."""
    sourced = [j for j in source_known_companies(ats_companies) if "error" not in j]
    errors = [j for j in source_known_companies(ats_companies) if "error" in j]

    registry = JobRegistry.load(registry_path)
    fresh_items = [{
        "canonical_id": canonical_id(j["ats"], j["company"], j["id"]),
        "title": j["title"], "company": j["company"], "location": j.get("location", ""),
        "url": j.get("url", ""), "score": None,
    } for j in sourced]
    registry.poll(fresh_items)
    registry.save(registry_path)

    kept, duplicates = dedupe_against_existing(
        [{"title": j["title"], "company": j["company"], **j} for j in sourced],
        existing_pairs if existing_pairs is not None else set(),
    )

    integrity_flags = []
    scored_rows = []
    for job in kept:
        posting_text = job.get("content_text") or job.get("title", "")
        check = integrity.check_posting(posting_text, company_name=job.get("company"))
        if check["verdict"] == "flagged":
            integrity_flags.append({"job": job["title"], "company": job["company"], "check": check})

        fit = scoring.compute_fit(
            candidate_skills=profile["skills"], candidate_years=profile["years_experience"],
            candidate_target_locations=profile["target_locations"], candidate_languages=profile.get("languages", {}),
            posting_text=posting_text, posting_location=job.get("location", ""),
        )
        scored_rows.append({
            "Role": job["title"], "Company": job["company"], "Score": fit.total_score or 0,
            "City": job.get("location", ""), "Status": "Not Applied",
            "Verification": "Confirmed" if fit.gates.get("location") and fit.gates["location"].status == "PASS" else "Needs Verification",
            "Apply Via": job.get("url", ""), "Notes / Flags": "; ".join(fit.notes),
            "Source": "Pipeline run", "Last Verified": "",
            "_verdict": fit.verdict, "_gate_fail": fit.total_score is None,
        })

    prefs = PreferenceStore.load(preferences_path)
    kept_rows, auto_excluded = prefs.apply_accepted_rules(scored_rows)

    active_rows = [r for r in kept_rows if not r["_gate_fail"] and (r["Score"] or 0) >= 60]
    observation_rows = [
        {**r, "Exclusion Reason": "Gate failed" if r["_gate_fail"] else "Below score threshold"}
        for r in kept_rows if r not in active_rows
    ]
    for row in active_rows + observation_rows:
        row.pop("_verdict", None)
        row.pop("_gate_fail", None)

    tracker_path = None
    if tracker_output_path:
        company_watch_rows = company_watch_from_rows(active_rows, observation_rows)
        build_tracker(tracker_output_path, candidate_name=candidate_name, active_rows=active_rows,
                       observation_rows=observation_rows, company_watch_rows=company_watch_rows)
        tracker_path = str(tracker_output_path)

    return PipelineRunResult(
        sourced_count=len(sourced), new_count=len(kept), duplicate_count=len(duplicates),
        active_rows=active_rows, observation_rows=observation_rows,
        auto_excluded_rows=auto_excluded, integrity_flags=integrity_flags, tracker_path=tracker_path,
    )
