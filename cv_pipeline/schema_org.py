"""Universal job-posting extraction via schema.org `JobPosting` structured
data (the same JSON-LD markup career sites embed for Google-for-Jobs rich
results).

Why this matters: every vendor-specific ATS client in ats_clients.py needs
its own endpoint, auth, and response shape, and some ATS vendors (iCIMS,
Taleo) have NO public API at all (see references/ats-api-sourcing.md).
schema.org JobPosting sidesteps all of that — any career page that wants
to show up as a Google-for-Jobs rich result (most do, it's free SEO)
embeds the same standardized JSON-LD block regardless of which of the
dozens of ATS platforms sits behind it. One parser works across
Greenhouse, Lever, Workday, iCIMS, a company's own custom career page, or
anything else, as long as that page implements the markup — reading the
markup instead of the page layout also means it keeps working through a
site redesign.

This module only PARSES html you already fetched; it does not fetch pages
itself (reuse whatever fetch path — requests, browser_exec, Firecrawl —
already has the HTML).
"""
from __future__ import annotations

import json
import re
from typing import Optional

_LD_JSON_RE = re.compile(
    r'<script[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)


def _iter_json_objects(raw_blocks: list[str]):
    for block in raw_blocks:
        try:
            data = json.loads(block.strip())
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(data, list):
            for item in data:
                yield item
        elif isinstance(data, dict):
            # @graph wraps multiple typed objects under one JSON-LD block.
            if "@graph" in data and isinstance(data["@graph"], list):
                for item in data["@graph"]:
                    yield item
            else:
                yield data


def _is_job_posting(obj: dict) -> bool:
    t = obj.get("@type")
    if isinstance(t, list):
        return "JobPosting" in t
    return t == "JobPosting"


def _str_or_none(v) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, (str, int, float)):
        return str(v)
    if isinstance(v, dict):
        return v.get("name") or v.get("value")
    return None


def _normalize(obj: dict, source_url: Optional[str] = None) -> dict:
    org = obj.get("hiringOrganization") or {}
    if isinstance(org, list):
        org = org[0] if org else {}
    location = obj.get("jobLocation") or {}
    if isinstance(location, list):
        location = location[0] if location else {}
    address = location.get("address", {}) if isinstance(location, dict) else {}
    if isinstance(address, list):
        address = address[0] if address else {}
    salary = obj.get("baseSalary") or {}
    salary_value = salary.get("value", {}) if isinstance(salary, dict) else {}
    if isinstance(salary_value, (int, float)):
        salary_value = {"minValue": salary_value, "maxValue": salary_value}
    employment_type = obj.get("employmentType")
    if isinstance(employment_type, list):
        employment_type = ", ".join(str(e) for e in employment_type)
    job_location_type = obj.get("jobLocationType")
    is_remote = (
        job_location_type == "TELECOMMUTE"
        if job_location_type is not None else None
    )
    identifier = obj.get("identifier")
    identifier_value = identifier.get("value") if isinstance(identifier, dict) else identifier

    return {
        "title": obj.get("title"),
        "description": obj.get("description"),
        "date_posted": obj.get("datePosted"),
        "valid_through": obj.get("validThrough"),
        "employment_type": employment_type,
        "company": _str_or_none(org) if isinstance(org, dict) else _str_or_none(org),
        "company_url": org.get("sameAs") or org.get("url") if isinstance(org, dict) else None,
        "location_locality": address.get("addressLocality") if isinstance(address, dict) else None,
        "location_region": address.get("addressRegion") if isinstance(address, dict) else None,
        "location_country": address.get("addressCountry") if isinstance(address, dict) else None,
        "remote": is_remote,
        "salary_currency": salary.get("currency") if isinstance(salary, dict) else None,
        "salary_min": salary_value.get("minValue") if isinstance(salary_value, dict) else None,
        "salary_max": salary_value.get("maxValue") if isinstance(salary_value, dict) else None,
        "salary_unit": salary_value.get("unitText") if isinstance(salary_value, dict) else None,
        "identifier": identifier_value,
        "url": obj.get("url") or source_url,
        "source_url": source_url,
    }


def extract_job_postings(html: str, source_url: Optional[str] = None) -> list[dict]:
    """Returns one normalized dict per `JobPosting` JSON-LD object found in
    `html`. Empty list means the page doesn't publish this markup — not
    necessarily an error, just fall back to the page's own ATS-specific
    scraping method. Malformed/partial JSON-LD blocks are skipped rather
    than raising, since a parse failure on one block shouldn't block
    extraction of the others on the same page."""
    raw_blocks = _LD_JSON_RE.findall(html)
    postings = []
    for obj in _iter_json_objects(raw_blocks):
        if isinstance(obj, dict) and _is_job_posting(obj):
            postings.append(_normalize(obj, source_url=source_url))
    return postings


def has_job_posting_markup(html: str) -> bool:
    """Quick check without full normalization — useful when deciding
    whether a company's career site is worth adding to the universal-
    extraction path vs needing a vendor-specific or browser-based scrape."""
    raw_blocks = _LD_JSON_RE.findall(html)
    return any(
        isinstance(obj, dict) and _is_job_posting(obj)
        for obj in _iter_json_objects(raw_blocks)
    )
