import openpyxl  # ensure dependency presence doesn't clash; not used directly here

from cv_pipeline.html_report import build_html_report


def test_build_html_report_creates_file(tmp_path):
    active_rows = [{"Role": "AI Engineer", "Company": "Acme", "Score": 80, "City": "Riyadh",
                     "Status": "Applied", "Apply Via": "https://acme.com/jobs/1"}]
    observation_rows = [{"Role": "Senior Role", "Company": "Acme", "Score": 30, "City": "Riyadh",
                          "Status": "Needs Verification", "Apply Via": "https://acme.com/jobs/2",
                          "Exclusion Reason": "Seniority Mismatch"}]
    output = tmp_path / "report.html"
    build_html_report(output, candidate_name="Test Candidate", active_rows=active_rows,
                       observation_rows=observation_rows, outcome_summary={"Applied": 1})

    assert output.exists()
    html = output.read_text(encoding="utf-8")
    assert "Test Candidate" in html
    assert "AI Engineer" in html
    assert "Seniority Mismatch" in html
    assert 'href="https://acme.com/jobs/1"' in html
    assert "badge-applied" in html
