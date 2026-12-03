"""End-to-end demo of the pipeline using entirely fictional data — run this
to see every stage work together: integrity check -> score -> registry diff
-> tracker build -> preference-rule learning -> interview prep -> outcome
tracking. No real candidate or company data anywhere in this file.

Run: python examples/demo.py
"""
from __future__ import annotations

import json
from pathlib import Path

from cv_pipeline import integrity, interview_prep, scoring
from cv_pipeline.outcome import OutcomeTracker, draft_followup
from cv_pipeline.preferences import PreferenceStore
from cv_pipeline.registry import JobRegistry, canonical_id
from cv_pipeline.tracker import build_tracker, company_watch_from_rows

HERE = Path(__file__).parent
OUT = HERE / "demo_output"
OUT.mkdir(exist_ok=True)

profile = json.loads((HERE / "fictional_profile.json").read_text())
posting = json.loads((HERE / "fictional_posting.json").read_text())


def main() -> None:
    # 1. Integrity + scam check on the posting text before trusting it.
    check = integrity.check_posting(posting["text"], company_name=posting["company"])
    print("1. Integrity/scam check:", check["verdict"])

    # 2. Score the posting against the candidate profile.
    fit = scoring.compute_fit(
        candidate_skills=profile["skills"], candidate_years=profile["years_experience"],
        candidate_target_locations=profile["target_locations"], candidate_languages=profile["languages"],
        posting_text=posting["text"], posting_location=posting["location"],
        posting_required_years=posting["required_years"],
        posting_required_languages=posting["required_languages"],
    )
    print(f"2. Fit score: {fit.total_score} ({fit.verdict}), partial={fit.partial}")

    # 3. Register this posting and simulate a later re-poll (it's still open).
    registry = JobRegistry.load(OUT / "registry.json")
    cid = canonical_id("greenhouse", "fictional-example-corp", "1")
    diff = registry.poll([{
        "canonical_id": cid, "title": posting["title"], "company": posting["company"],
        "location": posting["location"], "url": "https://example.invalid/jobs/1", "score": fit.total_score,
    }])
    registry.save(OUT / "registry.json")
    print(f"3. Registry diff: {len(diff['new'])} new, {len(diff['changed'])} changed, {len(diff['closed'])} closed")

    # 4. Build the Excel tracker from one active row (this demo posting)
    #    and one fictional observation row (excluded for seniority).
    active_rows = [{
        "Role": posting["title"], "Company": posting["company"], "Score": fit.total_score,
        "City": "Riyadh", "Status": "Not Applied", "Verification": "Confirmed",
        "Apply Via": "https://example.invalid/jobs/1", "Notes / Flags": "Demo row",
        "Source": "Demo", "Last Verified": "2026-01-01",
    }]
    observation_rows = [{
        "Role": "Senior AI Lead", "Company": posting["company"], "Score": 35.0,
        "City": "Riyadh", "Status": "Needs Verification", "Verification": "Unconfirmed",
        "Apply Via": "https://example.invalid/jobs/2", "Notes / Flags": "Too senior for this profile",
        "Source": "Demo", "Last Verified": "2026-01-01", "Exclusion Reason": "Seniority Mismatch",
    }]
    company_watch_rows = company_watch_from_rows(active_rows, observation_rows)
    build_tracker(OUT / "demo_tracker.xlsx", candidate_name=profile["name"],
                   active_rows=active_rows, observation_rows=observation_rows,
                   company_watch_rows=company_watch_rows)
    print(f"4. Tracker written: {OUT / 'demo_tracker.xlsx'}")

    # 5. 'Learned from you': simulate 3 removals for the same reason at the
    #    same company, then propose (never auto-apply) a filter rule.
    prefs = PreferenceStore.load(OUT / "preferences.json")
    for i in range(3):
        prefs.add_removal(f"demo-job-{i}", f"Senior Role {i}", posting["company"],
                           "Seniority Mismatch", matched_attribute=("company", posting["company"]))
    proposed = prefs.propose_rules(threshold=3)
    prefs.save(OUT / "preferences.json")
    print(f"5. Proposed rules (awaiting explicit accept/reject): {[r.rule_id for r in proposed]}")

    # 6. Interview prep pack for this posting.
    pack = interview_prep.build_prep_pack(
        job_title=posting["title"], company=posting["company"], posting_text=posting["text"],
        stage="Technical screen", star_examples=profile["star_examples"],
        profile_keywords=profile["skills"], posting_keywords=["python", "sql", "docker", "api", "kubernetes"],
    )
    (OUT / "demo_interview_prep.md").write_text(pack.markdown, encoding="utf-8")
    print(f"6. Interview prep written: {OUT / 'demo_interview_prep.md'}")
    print(f"   Requirement gaps found (never invented): {pack.requirement_gaps_to_address}")

    # 7. Outcome tracking + a drafted (never sent) follow-up.
    outcomes = OutcomeTracker.load(OUT / "outcomes.json")
    outcomes.log_event(cid, posting["title"], posting["company"], "Applied", note="Demo application")
    outcomes.save(OUT / "outcomes.json")
    followup = draft_followup(posting["title"], posting["company"], "2026-01-01", profile["name"])
    (OUT / "demo_followup_draft.txt").write_text(followup, encoding="utf-8")
    print(f"7. Outcome logged + follow-up drafted (not sent): {OUT / 'demo_followup_draft.txt'}")


if __name__ == "__main__":
    main()
