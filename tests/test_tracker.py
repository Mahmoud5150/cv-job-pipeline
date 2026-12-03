from pathlib import Path

import openpyxl

from cv_pipeline.tracker import build_tracker, company_watch_from_rows


def test_build_tracker_creates_expected_sheets(tmp_path):
    active_rows = [
        {"Role": "AI Engineer", "Company": "Acme", "Score": 82.3, "City": "Riyadh",
         "Status": "Not Applied", "Verification": "Confirmed", "Apply Via": "https://acme.com/jobs/1",
         "Notes / Flags": "Good fit", "Source": "Round 1", "Last Verified": "2026-01-01"},
    ]
    observation_rows = [
        {"Role": "Senior AI Lead", "Company": "Acme", "Score": 40.0, "City": "Riyadh",
         "Status": "Needs Verification", "Verification": "Unconfirmed", "Apply Via": "https://acme.com/jobs/2",
         "Notes / Flags": "Too senior", "Source": "Round 1", "Last Verified": "2026-01-01",
         "Exclusion Reason": "Seniority Mismatch"},
    ]
    company_watch_rows = company_watch_from_rows(active_rows, observation_rows)
    gdp_rows = [{"Program": "Acme GDP", "Company": "Acme", "Status": "Closed", "Opened": "2026-01-01",
                 "Closed/Deadline": "2026-02-01", "Tech/AI Relevant Track": "Yes",
                 "Nationality Req.": "Any", "Notes": "test", "Checked": "2026-01-01"}]

    output = tmp_path / "tracker.xlsx"
    build_tracker(output, candidate_name="Test Candidate", active_rows=active_rows,
                  observation_rows=observation_rows, company_watch_rows=company_watch_rows,
                  gdp_rows=gdp_rows)

    assert output.exists()
    wb = openpyxl.load_workbook(output)
    assert set(wb.sheetnames) == {"Summary", "Active Candidates", "Observation Watchlist",
                                   "Company Watch", "Graduate Programs (GDP)"}
    ws = wb["Active Candidates"]
    assert ws.cell(row=2, column=1).value == "AI Engineer"
    assert ws.cell(row=2, column=7).hyperlink is not None


def test_company_watch_only_includes_2plus_postings():
    active_rows = [
        {"Role": "A", "Company": "Acme", "Score": 80, "Source": "R1"},
        {"Role": "B", "Company": "Acme", "Score": 70, "Source": "R2"},
        {"Role": "C", "Company": "SoloCo", "Score": 90, "Source": "R1"},
    ]
    result = company_watch_from_rows(active_rows, [])
    companies = {r["Company"] for r in result}
    assert "Acme" in companies
    assert "SoloCo" not in companies
    acme_row = next(r for r in result if r["Company"] == "Acme")
    assert acme_row["# Postings Seen"] == 2
    assert acme_row["Best Score"] == 80.0
