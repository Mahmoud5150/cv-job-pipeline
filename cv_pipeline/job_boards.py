"""General remote-job-board and community sources — distinct from
ats_clients.py's company-specific ATS feeds, these are multi-employer
aggregators with their own public APIs.

All three confirmed live and working (Dec 2026):
- RemoteOK: public JSON API, no key, strong attribution requirement.
- Himalayas: a free public JSON API at a DIFFERENT host path than the
  main website — the website itself is Cloudflare-challenge-gated, but
  this API surface is open and unaffected (confirmed: 121,000+ jobs at
  check time).
- Hacker News "Who is hiring?" monthly thread: searched via the official,
  keyless Algolia HN Search API. A real, free, startup-heavy source for
  remote AI/ML roles not found on any conventional job board — the
  Dec 2026 thread alone had 68 comments matching "AI Engineer".
"""
from __future__ import annotations

import re
from typing import Optional

import requests

from .ats_clients import BROWSER_UA, DEFAULT_TIMEOUT

HN_ALGOLIA_BASE = "https://hn.algolia.com/api/v1"


def _get(url: str, **kwargs) -> requests.Response:
    kwargs.setdefault("timeout", DEFAULT_TIMEOUT)
    kwargs.setdefault("headers", {"User-Agent": BROWSER_UA})
    resp = requests.get(url, **kwargs)
    resp.raise_for_status()
    return resp


def remoteok_jobs() -> list[dict]:
    """GET remoteok.com/api -> a JSON array whose first element is a
    legal/attribution notice, not a job — skip it. ATTRIBUTION REQUIRED
    by RemoteOK's own API terms: link back to the job's RemoteOK URL
    wherever this data is displayed, or they'll suspend API access."""
    data = _get("https://remoteok.com/api").json()
    jobs = [item for item in data if "position" in item or "title" in item]
    return [{
        "source": "remoteok", "id": str(j.get("id", "")),
        "title": j.get("position") or j.get("title", ""), "company": j.get("company", ""),
        "location": j.get("location", ""), "url": j.get("url", ""),
        "tags": j.get("tags", []), "posted_at": j.get("date", ""),
        "attribution_required": True,
    } for j in jobs]


def himalayas_jobs(limit: int = 20, cursor: Optional[str] = None) -> dict:
    """GET himalayas.app/jobs/api (NOT himalayas.app/api — that path 404s/
    HTML-errors). This is a different surface from the main himalayas.app
    website, which is Cloudflare-challenge-gated — the API itself is NOT
    behind that gate. No key required; returns cursor-based pagination
    (use the returned nextCursor for the following page, do not use the
    deprecated offset param). Returns the raw {"jobs": [...], "nextCursor":
    ..., "totalCount": ...} dict so the caller can page through it."""
    params = {"limit": limit}
    if cursor:
        params["cursor"] = cursor
    return _get("https://himalayas.app/jobs/api", params=params).json()


def himalayas_jobs_flat(limit: int = 20, cursor: Optional[str] = None) -> list[dict]:
    """Convenience wrapper returning normalized dicts instead of the raw
    Himalayas schema."""
    data = himalayas_jobs(limit=limit, cursor=cursor)
    return [{
        "source": "himalayas", "title": j.get("title", ""), "company": j.get("companyName", ""),
        "company_slug": j.get("companySlug", ""),
        "location_restrictions": j.get("locationRestrictions", []),
        "min_salary": j.get("minSalary"), "max_salary": j.get("maxSalary"),
        "seniority": j.get("seniority", []), "employment_type": j.get("employmentType", ""),
    } for j in data.get("jobs", [])]


def hn_latest_who_is_hiring_thread() -> Optional[dict]:
    """Finds the most recent official 'Ask HN: Who is hiring?' thread
    (posted monthly by the `whoishiring` bot account) via the Algolia HN
    Search API's date-sorted endpoint — do not use the relevance-sorted
    `/search` endpoint for this, it does not reliably surface the latest
    one. Returns {"objectID", "title", "created_at"} or None."""
    data = _get(f"{HN_ALGOLIA_BASE}/search_by_date",
                params={"tags": "story,author_whoishiring", "hitsPerPage": 5}).json()
    for hit in data.get("hits", []):
        if hit.get("title", "").lower().startswith("ask hn: who is hiring"):
            return {"objectID": hit["objectID"], "title": hit["title"], "created_at": hit["created_at"]}
    return None


def hn_search_thread_comments(story_id: str, query: str, hits_per_page: int = 20) -> list[dict]:
    """Keyword-search within one specific HN thread's comments (e.g. the
    latest Who-is-hiring thread's objectID) via Algolia. Returns cleaned
    (HTML-stripped) comment text plus author and permalink — a strong,
    free, startup-heavy source for remote AI/ML roles that never appear
    on a conventional job board."""
    data = _get(f"{HN_ALGOLIA_BASE}/search", params={
        "tags": f"comment,story_{story_id}", "query": query, "hitsPerPage": hits_per_page,
    }).json()
    out = []
    for hit in data.get("hits", []):
        text = re.sub(r"<[^>]+>", " ", hit.get("comment_text") or "")
        out.append({
            "source": "hn_who_is_hiring", "comment_id": hit.get("objectID", ""),
            "author": hit.get("author", ""), "text": text.strip(),
            "url": f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}",
            "created_at": hit.get("created_at", ""),
        })
    return out


def hn_search_latest_who_is_hiring(query: str, hits_per_page: int = 20) -> list[dict]:
    """One-call convenience: find the latest thread, then search it."""
    thread = hn_latest_who_is_hiring_thread()
    if thread is None:
        return []
    return hn_search_thread_comments(thread["objectID"], query, hits_per_page=hits_per_page)
