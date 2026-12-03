"""Command-line entrypoint tying the pipeline modules together.

This mirrors the /scrape /rank /apply /interview /outcome stage split from
SKILL.md and the ai-job-search-style command set, as a real CLI instead of
only an agent-followed procedure. An AI agent (Claude Code, Hermes, etc.)
can call these subcommands directly instead of re-deriving the logic each
time.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import integrity, scoring
from .html_report import build_html_report
from .preferences import PreferenceStore
from .profile_extract import extract_profile
from .registry import JobRegistry
from .salary import assess_offer, load_benchmarks, lookup_benchmark
from .tracker import build_tracker, company_watch_from_rows


def _read_json(path: str) -> object:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def cmd_check(args: argparse.Namespace) -> int:
    text = Path(args.posting_file).read_text(encoding="utf-8")
    result = integrity.check_posting(text, company_name=args.company, company_domain=args.domain)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["verdict"] == "clean" else 1


def cmd_score(args: argparse.Namespace) -> int:
    profile = _read_json(args.profile)
    posting = _read_json(args.posting)
    result = scoring.compute_fit(
        candidate_skills=profile["skills"],
        candidate_years=profile["years_experience"],
        candidate_target_locations=profile["target_locations"],
        candidate_languages=profile.get("languages", {}),
        posting_text=posting["text"],
        posting_location=posting.get("location", ""),
        posting_required_years=posting.get("required_years"),
        posting_required_languages=posting.get("required_languages"),
        behavioral_fit_score=profile.get("behavioral_fit_score"),
        career_alignment_score=profile.get("career_alignment_score"),
    )
    print(json.dumps({
        "gates": {k: v.status for k, v in result.gates.items()},
        "dimension_scores": result.dimension_scores,
        "partial": result.partial,
        "total_score": result.total_score,
        "verdict": result.verdict,
        "notes": result.notes,
    }, indent=2, ensure_ascii=False))
    return 0


def cmd_registry_poll(args: argparse.Namespace) -> int:
    registry = JobRegistry.load(args.registry)
    fresh_items = _read_json(args.fresh_items)
    diff = registry.poll(fresh_items)
    registry.save(args.registry)
    print(json.dumps(diff, indent=2, ensure_ascii=False))
    return 0


def cmd_prefer_propose(args: argparse.Namespace) -> int:
    store = PreferenceStore.load(args.store)
    new_rules = store.propose_rules(threshold=args.threshold)
    store.save(args.store)
    print(json.dumps([r.to_dict() for r in new_rules], indent=2, ensure_ascii=False))
    return 0


def cmd_prefer_decide(args: argparse.Namespace) -> int:
    store = PreferenceStore.load(args.store)
    store.decide(args.rule_id, accept=args.accept)
    store.save(args.store)
    print(f"Rule {args.rule_id} {'accepted' if args.accept else 'rejected'}.")
    return 0


def cmd_tracker_build(args: argparse.Namespace) -> int:
    active_rows = _read_json(args.active)
    observation_rows = _read_json(args.observation)
    gdp_rows = _read_json(args.gdp) if args.gdp else None
    company_watch_rows = company_watch_from_rows(active_rows, observation_rows)
    build_tracker(
        args.output, candidate_name=args.candidate_name,
        active_rows=active_rows, observation_rows=observation_rows,
        company_watch_rows=company_watch_rows, gdp_rows=gdp_rows,
    )
    print(f"Wrote {args.output}")
    return 0


def cmd_extract_profile(args: argparse.Namespace) -> int:
    text = Path(args.cv_text_file).read_text(encoding="utf-8")
    extracted = extract_profile(text)
    profile_dict = extracted.to_profile_dict()
    if args.output:
        Path(args.output).write_text(json.dumps(profile_dict, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote {args.output}")
    else:
        print(json.dumps(profile_dict, indent=2, ensure_ascii=False))
    if extracted.needs_review:
        print("\nNeeds review:", file=sys.stderr)
        for note in extracted.needs_review:
            print(f"  - {note}", file=sys.stderr)
    return 0


def cmd_html_report(args: argparse.Namespace) -> int:
    active_rows = _read_json(args.active)
    observation_rows = _read_json(args.observation)
    outcome_summary = _read_json(args.outcome_summary) if args.outcome_summary else None
    build_html_report(args.output, candidate_name=args.candidate_name, active_rows=active_rows,
                       observation_rows=observation_rows, outcome_summary=outcome_summary)
    print(f"Wrote {args.output}")
    return 0


def cmd_salary_check(args: argparse.Namespace) -> int:
    benchmarks = load_benchmarks(args.benchmarks)
    benchmark = lookup_benchmark(benchmarks, args.role, args.location)
    result = assess_offer(benchmark, args.offer)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cv-pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", help="Run the integrity + scam check on a posting's text")
    p.add_argument("posting_file")
    p.add_argument("--company")
    p.add_argument("--domain")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("score", help="Score one posting against a candidate profile")
    p.add_argument("profile", help="Path to a profile JSON file")
    p.add_argument("posting", help="Path to a posting JSON file")
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("registry-poll", help="Diff a fresh source poll against the saved registry")
    p.add_argument("registry", help="Path to the registry JSON file (created if missing)")
    p.add_argument("fresh_items", help="Path to a JSON list of fresh items from a re-poll")
    p.set_defaults(func=cmd_registry_poll)

    p = sub.add_parser("prefer-propose", help="Scan removals for a shared-reason pattern and propose a rule")
    p.add_argument("store", help="Path to the preferences JSON file")
    p.add_argument("--threshold", type=int, default=3)
    p.set_defaults(func=cmd_prefer_propose)

    p = sub.add_parser("prefer-decide", help="Accept or reject a proposed rule")
    p.add_argument("store")
    p.add_argument("rule_id")
    p.add_argument("--accept", action="store_true")
    p.add_argument("--reject", dest="accept", action="store_false")
    p.set_defaults(func=cmd_prefer_decide)

    p = sub.add_parser("tracker-build", help="Build the Excel tracker from active/observation JSON rows")
    p.add_argument("--active", required=True)
    p.add_argument("--observation", required=True)
    p.add_argument("--gdp")
    p.add_argument("--candidate-name", required=True)
    p.add_argument("--output", required=True)
    p.set_defaults(func=cmd_tracker_build)

    p = sub.add_parser("extract-profile", help="Heuristically extract a structured profile from raw CV text")
    p.add_argument("cv_text_file", help="Path to a plain-text dump of the CV")
    p.add_argument("--output", help="Write the profile JSON here instead of stdout")
    p.set_defaults(func=cmd_extract_profile)

    p = sub.add_parser("html-report", help="Build an offline HTML dashboard from active/observation JSON rows")
    p.add_argument("--active", required=True)
    p.add_argument("--observation", required=True)
    p.add_argument("--outcome-summary", help="Path to a JSON {status: count} dict")
    p.add_argument("--candidate-name", required=True)
    p.add_argument("--output", required=True)
    p.set_defaults(func=cmd_html_report)

    p = sub.add_parser("salary-check", help="Assess an offer against a salary benchmark file")
    p.add_argument("benchmarks", help="Path to a JSON benchmark file (see cv_pipeline.salary)")
    p.add_argument("--role", required=True)
    p.add_argument("--location", required=True)
    p.add_argument("--offer", type=float, help="Offered amount to compare, if known")
    p.set_defaults(func=cmd_salary_check)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
