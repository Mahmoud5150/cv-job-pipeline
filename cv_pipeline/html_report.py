"""Offline HTML dashboard generator (closes the gap: no local, no-OAuth
report of the pipeline's current state). Pure local files in, one static
HTML file out — no server, no account, nothing leaves the machine.
"""
from __future__ import annotations

from pathlib import Path

STYLE = """
<style>
body { font-family: system-ui, sans-serif; margin: 2rem; color: #1a1a1a; }
h1 { margin-bottom: 0.2rem; }
.meta { color: #666; margin-bottom: 1.5rem; }
table { border-collapse: collapse; width: 100%; margin-bottom: 2rem; }
th, td { border: 1px solid #ddd; padding: 6px 10px; text-align: left; font-size: 14px; }
th { background: #1F4E78; color: white; }
tr:nth-child(even) { background: #f7f7f7; }
.badge { padding: 2px 8px; border-radius: 10px; font-size: 12px; }
.badge-applied { background: #cfe2ff; }
.badge-interview { background: #fff3cd; }
.badge-offer { background: #d4edda; }
.badge-rejected { background: #f8d7da; }
</style>
"""

STATUS_BADGE_CLASS = {
    "Applied": "badge-applied", "Interview": "badge-interview",
    "Offer": "badge-offer", "Rejected": "badge-rejected",
}


def _rows_to_table(rows: list[dict], headers: list[str]) -> str:
    head = "".join(f"<th>{h}</th>" for h in headers)
    body_rows = []
    for row in rows:
        cells = []
        for h in headers:
            value = row.get(h, "")
            if h == "Status" and value in STATUS_BADGE_CLASS:
                value = f'<span class="badge {STATUS_BADGE_CLASS[value]}">{value}</span>'
            elif h == "Apply Via" and isinstance(value, str) and value.startswith("http"):
                value = f'<a href="{value}" target="_blank">link</a>'
            cells.append(f"<td>{value}</td>")
        body_rows.append("<tr>" + "".join(cells) + "</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"


def build_html_report(
    path: str | Path, candidate_name: str, active_rows: list[dict], observation_rows: list[dict],
    outcome_summary: dict | None = None,
) -> None:
    active_headers = ["Role", "Company", "Score", "City", "Status", "Apply Via"]
    obs_headers = active_headers + ["Exclusion Reason"]

    sections = [f"<h1>{candidate_name} — Job Pipeline Dashboard</h1>",
                f'<p class="meta">Generated offline. {len(active_rows)} active, {len(observation_rows)} observation.</p>']

    if outcome_summary:
        sections.append("<h2>Outcome summary</h2><ul>")
        for status, count in outcome_summary.items():
            sections.append(f"<li>{status}: {count}</li>")
        sections.append("</ul>")

    sections.append("<h2>Active Candidates</h2>")
    sections.append(_rows_to_table(active_rows, active_headers))
    sections.append("<h2>Observation Watchlist</h2>")
    sections.append(_rows_to_table(observation_rows, obs_headers))

    html = f"<!doctype html><html><head><meta charset='utf-8'>{STYLE}</head><body>{''.join(sections)}</body></html>"
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(html, encoding="utf-8")
