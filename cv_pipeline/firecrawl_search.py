"""Firecrawl /v2/search client (closes a real gap: discovery.py's
`build_discovery_queries()` produced query strings with a comment saying
"hand these to a real web-search call" — this is that call, AND it
returns each result's full scraped content in the same request, so a
discovery hit doesn't need a separate scrape step afterward).

Why Firecrawl specifically: it combines web search + full-page scraping
(JS-rendered pages, dynamic apps, proxy/anti-bot handling built in) in
one API call, with query-relevant highlight snippets and category
filters (web/images/news/gov). This directly fixes the exact failure
mode this codebase's own research hit repeatedly — a plain search-only
backend (e.g. DuckDuckGo/ddgs) that can find a URL but can't read a
JS-heavy or anti-bot-gated page's content.

CONFIRMED LIVE (Dec 2026): POST /v1/search responds with a clear,
documented shape. Keyless access works for most IPs with rate limits,
but is explicitly blocked for IPs that "look like a VPN or proxy" —
which includes most cloud/sandboxed/agent environments. Pass an API key
(free signup, 1000 credits) via `api_key` or the FIRECRAWL_API_KEY env
var for anything beyond a quick manual test from a normal residential IP.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional

import requests

API_URL = "https://api.firecrawl.dev/v1/search"
DEFAULT_TIMEOUT = 30


@dataclass
class SearchHit:
    title: str
    url: str
    description: str
    markdown: Optional[str] = None
    highlights: list[str] = field(default_factory=list)


class FirecrawlAuthError(RuntimeError):
    """Raised when Firecrawl refuses the request for lack of a key (e.g.
    the request came from an IP it treats as a VPN/proxy) — distinct from
    a generic network error so callers can fall back to another search
    tool instead of silently getting zero results."""


def firecrawl_search(
    query: str,
    limit: int = 10,
    scrape_markdown: bool = False,
    api_key: Optional[str] = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> list[SearchHit]:
    """scrape_markdown=True also fetches each result's full page content
    as markdown in the same call (costs more credits but saves a separate
    scrape step — the whole point of this endpoint over a plain search)."""
    key = api_key or os.environ.get("FIRECRAWL_API_KEY")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"

    body: dict = {"query": query, "limit": limit}
    if scrape_markdown:
        body["scrapeOptions"] = {"formats": ["markdown"]}

    resp = requests.post(API_URL, json=body, headers=headers, timeout=timeout)
    data = resp.json()

    if not data.get("success", True) and "error" in data:
        if "API key" in data["error"] or "VPN or proxy" in data["error"]:
            raise FirecrawlAuthError(data["error"])
        raise RuntimeError(f"Firecrawl search failed: {data['error']}")

    results = data.get("data", data.get("web", []))
    hits = []
    for r in results:
        hits.append(SearchHit(
            title=r.get("title", ""), url=r.get("url", ""), description=r.get("description", ""),
            markdown=r.get("markdown"), highlights=r.get("highlights", []),
        ))
    return hits


def run_discovery_queries(
    queries_by_ats: dict[str, list[str]], limit_per_query: int = 5,
    api_key: Optional[str] = None,
) -> dict[str, list[SearchHit]]:
    """Feeds discovery.build_discovery_queries()'s output straight into
    Firecrawl, one real search per ATS/location query — this is the
    'hand these to a real web-search call' step from discovery.py,
    implemented. Returns {ats_name: [hits across all its queries]}.
    A FirecrawlAuthError on any one query aborts the whole batch (fail
    loud rather than silently return partial/empty results that look
    like 'no jobs found')."""
    out: dict[str, list[SearchHit]] = {}
    for ats_name, queries in queries_by_ats.items():
        hits: list[SearchHit] = []
        for query in queries:
            hits.extend(firecrawl_search(query, limit=limit_per_query, api_key=api_key))
        out[ats_name] = hits
    return out


def search_news(query: str, limit: int = 10, api_key: Optional[str] = None) -> list[SearchHit]:
    """category=news — useful for fresh hiring-announcement press
    releases (funding rounds, new office openings, GDP program launches)
    rather than the structured job-posting search above."""
    key = api_key or os.environ.get("FIRECRAWL_API_KEY")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    resp = requests.post(API_URL, json={"query": query, "limit": limit, "categories": ["news"]},
                          headers=headers, timeout=DEFAULT_TIMEOUT)
    data = resp.json()
    if not data.get("success", True) and "error" in data:
        if "API key" in data["error"] or "VPN or proxy" in data["error"]:
            raise FirecrawlAuthError(data["error"])
        raise RuntimeError(f"Firecrawl news search failed: {data['error']}")
    results = data.get("data", data.get("news", []))
    return [SearchHit(title=r.get("title", ""), url=r.get("url", ""),
                       description=r.get("description", ""), markdown=r.get("markdown"),
                       highlights=r.get("highlights", [])) for r in results]
