"""Tests for schema.org JobPosting extraction. The fixture JSON-LD below
follows the real, documented schema.org JobPosting vocabulary used for
Google-for-Jobs rich results (field shapes cross-checked against three
independent extraction-tool docs while researching this)."""
import json

from cv_pipeline import schema_org

SAMPLE_JOB_LD = {
    "@context": "https://schema.org/",
    "@type": "JobPosting",
    "title": "Senior Data Engineer",
    "description": "Build and maintain our data pipelines.",
    "datePosted": "2026-11-01",
    "validThrough": "2026-12-31",
    "employmentType": "FULL_TIME",
    "hiringOrganization": {
        "@type": "Organization",
        "name": "Acme Corp",
        "sameAs": "https://acme.com",
    },
    "jobLocation": {
        "@type": "Place",
        "address": {
            "@type": "PostalAddress",
            "addressLocality": "Riyadh",
            "addressRegion": "Riyadh Province",
            "addressCountry": "SA",
        },
    },
    "baseSalary": {
        "@type": "MonetaryAmount",
        "currency": "SAR",
        "value": {
            "@type": "QuantitativeValue",
            "minValue": 15000,
            "maxValue": 22000,
            "unitText": "MONTH",
        },
    },
    "identifier": {"@type": "PropertyValue", "value": "ACME-123"},
    "url": "https://acme.com/careers/senior-data-engineer",
}


def _html_with(ld_objects) -> str:
    body = json.dumps(ld_objects)
    return f'<html><head><script type="application/ld+json">{body}</script></head><body></body></html>'


def test_extract_job_postings_single_object():
    html = _html_with(SAMPLE_JOB_LD)
    postings = schema_org.extract_job_postings(html)
    assert len(postings) == 1
    p = postings[0]
    assert p["title"] == "Senior Data Engineer"
    assert p["company"] == "Acme Corp"
    assert p["company_url"] == "https://acme.com"
    assert p["location_locality"] == "Riyadh"
    assert p["location_country"] == "SA"
    assert p["salary_min"] == 15000
    assert p["salary_max"] == 22000
    assert p["salary_currency"] == "SAR"
    assert p["identifier"] == "ACME-123"
    assert p["date_posted"] == "2026-11-01"
    assert p["valid_through"] == "2026-12-31"


def test_extract_job_postings_list_of_objects():
    second = dict(SAMPLE_JOB_LD, title="Junior Data Engineer")
    html = _html_with([SAMPLE_JOB_LD, second])
    postings = schema_org.extract_job_postings(html)
    assert len(postings) == 2
    titles = {p["title"] for p in postings}
    assert titles == {"Senior Data Engineer", "Junior Data Engineer"}


def test_extract_job_postings_graph_wrapped():
    html = _html_with({"@context": "https://schema.org/", "@graph": [
        {"@type": "WebPage", "name": "Careers"},
        SAMPLE_JOB_LD,
    ]})
    postings = schema_org.extract_job_postings(html)
    assert len(postings) == 1
    assert postings[0]["title"] == "Senior Data Engineer"


def test_extract_job_postings_ignores_non_job_posting_types():
    html = _html_with({"@type": "Organization", "name": "Acme Corp"})
    postings = schema_org.extract_job_postings(html)
    assert postings == []


def test_extract_job_postings_remote_flag_from_telecommute():
    remote_job = dict(SAMPLE_JOB_LD, jobLocationType="TELECOMMUTE")
    html = _html_with(remote_job)
    postings = schema_org.extract_job_postings(html)
    assert postings[0]["remote"] is True


def test_extract_job_postings_returns_empty_on_no_markup():
    html = "<html><body><p>No structured data here.</p></body></html>"
    assert schema_org.extract_job_postings(html) == []


def test_extract_job_postings_skips_malformed_json_without_raising():
    html = (
        '<script type="application/ld+json">{not valid json</script>'
        '<script type="application/ld+json">' + json.dumps(SAMPLE_JOB_LD) + "</script>"
    )
    postings = schema_org.extract_job_postings(html)
    assert len(postings) == 1


def test_has_job_posting_markup_true_and_false():
    assert schema_org.has_job_posting_markup(_html_with(SAMPLE_JOB_LD)) is True
    assert schema_org.has_job_posting_markup("<html><body>nothing</body></html>") is False


def test_extract_job_postings_source_url_used_as_fallback():
    job_no_url = dict(SAMPLE_JOB_LD)
    del job_no_url["url"]
    html = _html_with(job_no_url)
    postings = schema_org.extract_job_postings(html, source_url="https://acme.com/jobs/1")
    assert postings[0]["url"] == "https://acme.com/jobs/1"
