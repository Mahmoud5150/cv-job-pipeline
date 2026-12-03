"""Generic Excel tracker builder (SKILL.md step 18). Parameterized by
candidate name and row data — no hardcoded candidate content lives here;
every real run supplies its own rows and the output file stays with
whoever ran it.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)
STATUS_OPTIONS = '"Not Applied,Applied,Interview,Offer,Rejected,Needs Verification,Do Not Apply"'

ACTIVE_HEADERS = ["Role", "Company", "Score", "City", "Status", "Verification",
                   "Apply Via", "Notes / Flags", "Source", "Last Verified"]
OBSERVATION_HEADERS = ACTIVE_HEADERS + ["Exclusion Reason"]
COMPANY_WATCH_HEADERS = ["Company", "# Postings Seen", "Roles Seen", "Best Score", "Rounds Found In", "Watch Note"]
GDP_HEADERS = ["Program", "Company", "Status", "Opened", "Closed/Deadline",
               "Tech/AI Relevant Track", "Nationality Req.", "Notes", "Checked"]


def _style_header(ws, headers: list[str]) -> None:
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"


def _write_rows(ws, rows: list[dict], headers: list[str], apply_via_col: Optional[str] = "Apply Via") -> None:
    for row in rows:
        values = [row.get(h, "") for h in headers]
        ws.append(values)
        if apply_via_col and apply_via_col in headers:
            idx = headers.index(apply_via_col) + 1
            cell = ws.cell(row=ws.max_row, column=idx)
            if isinstance(cell.value, str) and cell.value.startswith("http"):
                cell.hyperlink = cell.value
                cell.font = Font(color="1155CC", underline="single")


def build_tracker(
    path: str | Path,
    candidate_name: str,
    active_rows: list[dict],
    observation_rows: list[dict],
    company_watch_rows: Optional[list[dict]] = None,
    gdp_rows: Optional[list[dict]] = None,
) -> None:
    """Each row dict uses the ACTIVE_HEADERS / OBSERVATION_HEADERS / etc.
    keys above. Unknown keys are ignored; missing keys render blank."""
    wb = Workbook()

    summary = wb.active
    summary.title = "Summary"
    summary.column_dimensions["A"].width = 100
    summary.append([f"{candidate_name} — Job Shortlist Tracker"])
    summary["A1"].font = Font(bold=True, size=14)
    summary.append([""])
    notes = [
        "Active Candidates: real, currently-open postings scored against the candidate's profile.",
        "Observation Watchlist: real postings found but excluded (wrong seniority/stack/location/etc) — "
        "kept for re-checking later, not discarded. See the Exclusion Reason column.",
        "Company Watch: employers that posted 2+ times across all sourcing rounds — worth a standing check "
        "even with nothing open today.",
        "Graduate Programs (GDP): bank/company graduate-program intake windows, where known.",
        "Status column: fill in as you act (Not Applied/Applied/Interview/Offer/Rejected/Needs Verification/Do Not Apply).",
        "A live link does not guarantee the role is still accepting applications — re-check before applying.",
    ]
    for n in notes:
        summary.append([n])

    def status_validated_sheet(title: str, headers: list[str]):
        ws = wb.create_sheet(title)
        _style_header(ws, headers)
        if "Status" in headers:
            dv = DataValidation(type="list", formula1=STATUS_OPTIONS, allow_blank=True)
            ws.add_data_validation(dv)
            col_letter = get_column_letter(headers.index("Status") + 1)
            dv.add(f"{col_letter}2:{col_letter}1000")
        return ws

    ws_active = status_validated_sheet("Active Candidates", ACTIVE_HEADERS)
    _write_rows(ws_active, active_rows, ACTIVE_HEADERS)

    ws_obs = status_validated_sheet("Observation Watchlist", OBSERVATION_HEADERS)
    _write_rows(ws_obs, observation_rows, OBSERVATION_HEADERS)

    if company_watch_rows:
        ws_cw = wb.create_sheet("Company Watch")
        _style_header(ws_cw, COMPANY_WATCH_HEADERS)
        _write_rows(ws_cw, company_watch_rows, COMPANY_WATCH_HEADERS, apply_via_col=None)

    if gdp_rows:
        ws_gdp = wb.create_sheet("Graduate Programs (GDP)")
        _style_header(ws_gdp, GDP_HEADERS)
        _write_rows(ws_gdp, gdp_rows, GDP_HEADERS, apply_via_col=None)

    for ws in wb.worksheets:
        if ws.title == "Summary":
            continue
        for i, _ in enumerate(ws[1], start=1):
            ws.column_dimensions[get_column_letter(i)].width = 22

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def company_watch_from_rows(active_rows: list[dict], observation_rows: list[dict]) -> list[dict]:
    """Aggregate every employer appearing 2+ times across both lists."""
    from collections import defaultdict
    by_company: dict[str, dict] = defaultdict(lambda: {
        "roles": set(), "best_score": 0.0, "rounds": set(), "count": 0,
    })
    for row in active_rows + observation_rows:
        company = row.get("Company", "")
        if not company:
            continue
        agg = by_company[company]
        agg["count"] += 1
        agg["roles"].add(row.get("Role", ""))
        score = row.get("Score") or 0
        try:
            agg["best_score"] = max(agg["best_score"], float(score))
        except (TypeError, ValueError):
            pass
        if row.get("Source"):
            agg["rounds"].add(row["Source"])

    out = []
    for company, agg in by_company.items():
        if agg["count"] < 2:
            continue
        out.append({
            "Company": company,
            "# Postings Seen": agg["count"],
            "Roles Seen": ", ".join(sorted(r for r in agg["roles"] if r)),
            "Best Score": agg["best_score"],
            "Rounds Found In": ", ".join(sorted(agg["rounds"])),
            "Watch Note": "Posts repeatedly — worth a standing check even with nothing open today.",
        })
    return sorted(out, key=lambda r: -r["# Postings Seen"])
