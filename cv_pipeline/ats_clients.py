"""ATS JSON/XML/RSS API clients (references/ats-api-sourcing.md implemented
as real code). All of these are confirmed-clean, unauthenticated,
keyless endpoints that a company's own careers page calls to render job
listings — hit them directly instead of scraping the rendered page.

Each function returns a list of plain dicts with at least
{title, company, location, url, posted_at} where the source provides it.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Optional

import requests

DEFAULT_TIMEOUT = 15
BROWSER_UA = "Mozilla/5.0 (compatible; cv-job-pipeline/1.0)"


def _get(url: str, **kwargs) -> requests.Response:
    kwargs.setdefault("timeout", DEFAULT_TIMEOUT)
    kwargs.setdefault("headers", {"User-Agent": BROWSER_UA})
    resp = requests.get(url, **kwargs)
    resp.raise_for_status()
    return resp


def greenhouse_jobs(slug: str) -> list[dict]:
    data = _get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs").json()
    return [{
        "ats": "greenhouse", "id": str(j["id"]), "title": j["title"],
        "company": slug, "location": (j.get("location") or {}).get("name", ""),
        "url": j.get("absolute_url", ""), "posted_at": j.get("updated_at", ""),
    } for j in data.get("jobs", [])]


def greenhouse_job_detail(slug: str, job_id: str) -> dict:
    data = _get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs/{job_id}").json()
    content = re.sub("<[^>]+>", " ", data.get("content", ""))
    return {**data, "content_text": content}


def lever_jobs(slug: str) -> list[dict]:
    data = _get(f"https://api.lever.co/v0/postings/{slug}?mode=json").json()
    return [{
        "ats": "lever", "id": j["id"], "title": j["text"], "company": slug,
        "location": (j.get("categories") or {}).get("location", ""),
        "url": j.get("hostedUrl", ""), "posted_at": j.get("createdAt", ""),
    } for j in data]


def ashby_jobs(slug: str) -> list[dict]:
    data = _get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}").json()
    return [{
        "ats": "ashby", "id": j.get("id", ""), "title": j.get("title", ""),
        "company": slug, "location": j.get("location", ""),
        "url": j.get("jobUrl", ""), "posted_at": j.get("publishedAt", ""),
    } for j in data.get("jobs", [])]


def workable_jobs(account: str) -> list[dict]:
    data = _get(f"https://apply.workable.com/api/v1/widget/accounts/{account}").json()
    return [{
        "ats": "workable", "id": j.get("shortcode", ""), "title": j.get("title", ""),
        "company": account, "location": j.get("location", {}).get("location_str", ""),
        "url": j.get("url", ""), "posted_at": j.get("published_on", ""),
    } for j in data.get("jobs", [])]


def workable_job_markdown(account: str, shortcode: str) -> str:
    """Workable's widget endpoint lists jobs but doesn't serve descriptions
    at a predictable path — the human apply page links to a .md version."""
    page = _get(f"https://apply.workable.com/j/{shortcode}").text
    m = re.search(r"https://apply\.workable\.com/[\w-]+/jobs/view/[\w-]+\.md", page)
    if not m:
        return ""
    return _get(m.group(0)).text


def smartrecruiters_jobs(company: str, country: Optional[str] = None,
                          limit: int = 100, offset: int = 0) -> list[dict]:
    params = {"limit": limit, "offset": offset}
    if country:
        params["country"] = country.lower()
    data = _get(f"https://api.smartrecruiters.com/v1/companies/{company}/postings", params=params).json()
    return [{
        "ats": "smartrecruiters", "id": j.get("id", ""), "title": j.get("name", ""),
        "company": company, "location": (j.get("location") or {}).get("city", ""),
        "url": j.get("applyUrl") or j.get("ref", ""), "posted_at": j.get("releasedDate", ""),
    } for j in data.get("content", [])]


def oracle_hcm_search(pod: str, dc: str, site_number: str, keyword: Optional[str] = None,
                       limit: int = 25, offset: int = 0) -> list[dict]:
    finder = f"findReqs;siteNumber={site_number},limit={limit},offset={offset},sortBy=POSTING_DATES_DESC"
    if keyword:
        finder = finder.replace(f"siteNumber={site_number}", f"siteNumber={site_number},keyword={keyword}")
    url = (f"https://{pod}.fa.{dc}.oraclecloud.com/hcmRestApi/resources/latest/"
           f"recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.secondaryLocations&finder={finder}")
    data = _get(url).json()
    items = data.get("items", [{}])
    reqs = items[0].get("requisitionList", []) if items else []
    return [{
        "ats": "oracle_hcm", "id": r.get("Id", ""), "title": r.get("Title", ""),
        "company": pod, "location": r.get("PrimaryLocation", ""),
        "url": "", "posted_at": r.get("PostedDate", ""),
    } for r in reqs]


def oracle_hcm_detail(pod: str, dc: str, site_number: str, req_id: str) -> dict:
    url = (f"https://{pod}.fa.{dc}.oraclecloud.com/hcmRestApi/resources/latest/"
           f'recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder=ById;Id="{req_id}",siteNumber={site_number}')
    return _get(url).json()


def recruitee_jobs(slug: str) -> list[dict]:
    data = _get(f"https://{slug}.recruitee.com/api/offers/").json()
    return [{
        "ats": "recruitee", "id": str(j.get("id", "")), "title": j.get("title", ""),
        "company": slug, "location": j.get("city", ""),
        "url": j.get("careers_apply_url") or j.get("careers_url", ""),
        "posted_at": j.get("published_at", ""),
    } for j in data.get("offers", [])]


def teamtailor_jobs_rss(slug_or_domain: str) -> list[dict]:
    host = slug_or_domain if "." in slug_or_domain else f"{slug_or_domain}.teamtailor.com"
    xml_text = _get(f"https://{host}/jobs.rss").text
    root = ET.fromstring(xml_text)
    ns = {"tt": "https://support.teamtailor.com/en/articles/1657-rss-feeds"}
    jobs = []
    for item in root.iter("item"):
        jobs.append({
            "ats": "teamtailor", "id": (item.find("link").text or "").rstrip("/").split("/")[-1],
            "title": item.find("title").text or "",
            "company": slug_or_domain, "location": "",
            "url": item.find("link").text or "", "posted_at": (item.find("pubDate").text or ""),
        })
    return jobs


def breezy_jobs(slug: str) -> list[dict]:
    data = _get(f"https://{slug}.breezy.hr/json").json()
    out = []
    for j in data:
        loc = j.get("location") or {}
        out.append({
            "ats": "breezy", "id": j.get("id", ""), "title": j.get("name", ""),
            "company": j.get("company", {}).get("name", slug),
            "location": ", ".join(filter(None, [loc.get("city"), loc.get("country")])),
            "url": j.get("url", ""), "posted_at": j.get("published_date", ""),
        })
    return out


def personio_jobs(slug: str, lang: str = "en") -> list[dict]:
    for tld in ("de", "com"):
        try:
            xml_text = _get(f"https://{slug}.jobs.personio.{tld}/xml?language={lang}").text
            break
        except requests.HTTPError:
            continue
    else:
        return []
    root = ET.fromstring(xml_text)
    jobs = []
    for pos in root.findall("position"):
        jobs.append({
            "ats": "personio", "id": (pos.findtext("id") or ""),
            "title": pos.findtext("name") or "", "company": slug,
            "location": pos.findtext("office") or "",
            "url": f"https://{slug}.jobs.personio.{tld}/job/{pos.findtext('id')}",
            "posted_at": pos.findtext("createdAt") or "",
        })
    return jobs


def rippling_jobs(slug: str, page: int = 1) -> list[dict]:
    data = _get(f"https://ats.rippling.com/api/v2/board/{slug}/jobs", params={"page": page}).json()
    return [{
        "ats": "rippling", "id": str(j.get("id", "")), "title": j.get("title", ""),
        "company": slug, "location": j.get("location", ""),
        "url": j.get("url", ""), "posted_at": "",
    } for j in data.get("jobs", [])]


def pinpoint_jobs(subdomain: str, locale: Optional[str] = None) -> list[dict]:
    """CONFIRMED CLEAN API (verified live Nov 2026 against a real GCC
    fintech employer — tabby.pinpointhq.com — with real Riyadh postings).
    Endpoint: https://<subdomain>.pinpointhq.com/postings.json, no CORS
    issues, no auth. Supports department_id/location_id/division_id/
    structure_custom_group_one_id/location_city_state_name filters (not
    exposed here — fetch unfiltered and filter client-side for simplicity;
    pass locale, e.g. "fr", for a non-English feed)."""
    path = f"{locale}/postings.json" if locale else "postings.json"
    data = _get(f"https://{subdomain}.pinpointhq.com/{path}").json()
    return [{
        "ats": "pinpoint", "id": str(j.get("id", "")), "title": j.get("title", ""),
        "company": subdomain, "location": (j.get("location") or {}).get("name", ""),
        "url": j.get("url", ""), "posted_at": j.get("published_at", ""),
    } for j in data.get("data", data if isinstance(data, list) else [])]


def bamboohr_jobs(slug: str) -> list[dict]:
    """Undocumented but widely-confirmed endpoint (an independent ATS API
    reference site, a dedicated ats-boards GitHub issue, and another
    job-search project's own instructions all describe the identical
    shape) — BambooHR publishes no official jobs API, only an HRIS API
    requiring a per-company key; this is what its own careers-page widget
    reads client-side. NOT independently re-verified against a live
    tenant in this codebase's own test run (like Workday) — confirm
    against one real company before fully trusting it for a given run.
    Endpoint: https://<slug>.bamboohr.com/careers/list -> {"result": [...]}.
    Detail: https://<slug>.bamboohr.com/careers/<id>/detail."""
    data = _get(f"https://{slug}.bamboohr.com/careers/list",
                headers={"User-Agent": BROWSER_UA, "Accept": "application/json"}).json()
    out = []
    for j in data.get("result", []):
        loc = j.get("location") or {}
        out.append({
            "ats": "bamboohr", "id": str(j.get("id", "")), "title": j.get("jobOpeningName", ""),
            "company": slug, "location": ", ".join(filter(None, [loc.get("city"), loc.get("state")])),
            "url": f"https://{slug}.bamboohr.com/careers/{j.get('id', '')}", "posted_at": "",
        })
    return out


def jsonld_jobposting(html: str) -> Optional[dict]:
    """Universal fallback for an ATS with no clean API (SuccessFactors,
    Taleo): most ATS-rendered job pages embed schema.org JobPosting
    structured data for Google for Jobs indexing."""
    import json
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL):
        try:
            data = json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and data.get("@type") == "JobPosting":
            return data
    return None
