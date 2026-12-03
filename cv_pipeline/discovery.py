"""Sourcing discovery (closes the gap: ats_clients.py needed a company's
slug already known — nothing found it). Three pieces:

1. ATS slug discovery: try common slug variants against each ATS client
   until one returns real data.
2. A `site:` query-string builder for the discovery searches documented
   in references/ats-api-sourcing.md (still needs a real web-search call
   — this just builds the query strings, which is the mechanical part).
3. Static-bundle data extraction (references/browser-scraping-recipes.md
   section "Static SPA with no live API at all") as real code: fetch a
   page's <script src> bundles and regex out embedded JS object literals,
   for sites with no backend API that bake their data into the build.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Optional

import requests

from . import ats_clients

ATS_PROBES: dict[str, Callable[[str], list[dict]]] = {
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


def candidate_slugs(company_name: str) -> list[str]:
    """Common slug variants worth trying: lowercased, hyphenated, no
    spaces, first-word-only (for long legal names)."""
    base = company_name.strip().lower()
    no_punct = re.sub(r"[^\w\s-]", "", base)
    variants = {
        no_punct.replace(" ", ""),
        no_punct.replace(" ", "-"),
        no_punct.split()[0] if no_punct.split() else no_punct,
    }
    return [v for v in variants if v]


@dataclass
class DiscoveryResult:
    company_name: str
    ats: str
    slug: str
    jobs: list[dict]


def discover_company_ats(company_name: str, slugs: Optional[list[str]] = None) -> Optional[DiscoveryResult]:
    """Try each candidate slug against each known ATS probe, stop at the
    first one that returns real data. This is a best-effort guesser — a
    miss here doesn't mean the company has no ATS, just that this
    function couldn't guess the slug; fall back to the `site:` discovery
    queries below (which need a real web search) when it comes up empty."""
    for slug in (slugs or candidate_slugs(company_name)):
        for ats_name, probe in ATS_PROBES.items():
            try:
                jobs = probe(slug)
            except requests.RequestException:
                continue
            except Exception:
                continue
            if jobs:
                return DiscoveryResult(company_name=company_name, ats=ats_name, slug=slug, jobs=jobs)
    return None


ATS_DISCOVERY_QUERY_TEMPLATES = {
    "greenhouse": '(site:boards.greenhouse.io OR site:job-boards.greenhouse.io) ("{loc}")',
    "lever": 'site:jobs.lever.co ("{loc}")',
    "ashby": 'site:jobs.ashbyhq.com "{loc}"',
    "workable": 'site:apply.workable.com ("{loc}")',
    "smartrecruiters": 'site:jobs.smartrecruiters.com "{loc}"',
    "workday": 'site:myworkdayjobs.com "{loc}"',
    "oracle_hcm": 'site:oraclecloud.com inurl:CandidateExperience "{loc}"',
    "successfactors": '(site:successfactors.com OR site:successfactors.eu) "{loc}"',
    "taleo": 'site:taleo.net "{loc}"',
    "bamboohr": 'site:bamboohr.com inurl:careers "{loc}"',
    "teamtailor": 'site:teamtailor.com "{loc}"',
    "recruitee": 'site:recruitee.com ("{loc}")',
    "breezy": 'site:breezy.hr ("{loc}")',
    "personio": '(site:jobs.personio.de OR site:jobs.personio.com) "{loc}"',
    "rippling": 'site:ats.rippling.com "{loc}"',
    "pinpoint": 'site:pinpointhq.com "{loc}"',
    "icims": 'site:icims.com inurl:careers "{loc}"',
}


def build_discovery_queries(locations: list[str]) -> dict[str, list[str]]:
    """Returns {ats_name: [query_per_location, ...]} — hand these to a
    real web-search call; this function only builds the mechanical
    query strings (SKILL.md 9b's `site:` discovery pattern)."""
    out = {}
    for ats_name, template in ATS_DISCOVERY_QUERY_TEMPLATES.items():
        out[ats_name] = [template.format(loc=loc) for loc in locations]
    return out


def extract_static_bundle_data(page_html: str, bundle_fetcher: Callable[[str], str],
                                record_pattern: str = r'\{"?\w+"?:\s*"[^"]+?".*?\}') -> list[str]:
    """For a static SPA with zero XHR/fetch calls whose whole dataset is
    baked into the build (references/browser-scraping-recipes.md). Finds
    every <script src=...> bundle referenced by the page, fetches each
    with `bundle_fetcher` (e.g. a plain requests.get(url).text — injected
    so this stays testable without real network calls), and regex-matches
    object-literal-shaped records out of each bundle's text.

    Returns the raw matched text fragments — the caller still needs to
    clean up JS-literal syntax (unquoted keys, trailing commas) before
    json.loads, since that varies bundle to bundle."""
    script_srcs = re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', page_html)
    records = []
    for src in script_srcs:
        try:
            bundle_text = bundle_fetcher(src)
        except Exception:
            continue
        records.extend(re.findall(record_pattern, bundle_text, re.DOTALL))
    return records


def fix_js_literal(fragment: str) -> str:
    """Light cleanup to make a JS object-literal fragment JSON-parseable:
    quote bare keys, strip trailing commas. Not a full JS parser — a
    forgiving best-effort fixup, same tradeoff documented in the
    browser-scraping-recipes.md reference."""
    fragment = re.sub(r"([{,]\s*)([A-Za-z_$][\w$]*)\s*:", r'\1"\2":', fragment)
    fragment = re.sub(r",\s*([}\]])", r"\1", fragment)
    return fragment
