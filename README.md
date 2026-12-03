#  CV → Job Pipeline

A CV-to-job-shortlist pipeline — both a procedure for an AI agent to
follow (`SKILL.md`) **and now real, tested, runnable code**
(`cv_pipeline/`) implementing its core stages, built and refined across
multiple real runs.

## What it does

Given a candidate's CV and preferences, the pipeline:

1. **Sources** real postings via each target company's own ATS JSON/XML/RSS
   API — Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Oracle HCM,
   Recruitee, Teamtailor, Breezy HR, Personio, Rippling — hit directly with
   plain HTTP requests, plus a universal JSON-LD `JobPosting` fallback for
   ATSes with no clean API.
2. **Checks every posting's text** for prompt-injection payloads (zero-width
   chars, bidi overrides, instruction-shaped lines) and for scam signals
   aimed at the candidate (fee requests, WhatsApp-only contact, personal-
   email-domain "employers," pre-interview document requests) — advisory
   only, never auto-blocking.
3. **Deduplicates and registers** every posting under a stable canonical ID,
   diffing each re-poll into new/changed/closed/unchanged and flagging
   reposts — so a second run builds on the first instead of starting over.
4. **Scores** each surviving posting against a weighted fit rubric
   (technical skills, experience match, with location/language gates that
   give benefit-of-the-doubt rather than silently dropping ambiguous
   matches) — and never fabricates the two dimensions (behavioral fit,
   career alignment) that a plain CV import can't actually support; it
   returns an explicitly labeled partial score instead.
5. **Learns from what you remove.** State a reason when you exclude a
   posting; once enough removals share a reason + attribute (e.g. company,
   seniority), the pipeline *proposes* a filter rule — never auto-applies
   it. You explicitly accept or reject each one.
6. **Builds a sortable Excel tracker** — Active/Observation/Company-Watch/
   GDP sheets, status dropdowns, real hyperlinks, auto-filters.
7. **Preps for interviews** — a stage-specific question pack built from the
   posting's actual stated requirements and the candidate's own STAR
   examples, with requirement gaps surfaced honestly, never papered over.
8. **Tracks outcomes** — status history per posting, archives whatever CV/
   cover letter was actually sent, and drafts (never sends) a follow-up.
9. **Never submits or applies on anyone's behalf.** Every actual
   application requires the candidate's explicit go-ahead, every time —
   this pipeline stops at ranking, drafting, and prep.

## Install

```bash
git clone https://github.com/Mahmoud5150/cv-job-pipeline
cd cv-job-pipeline
pip install -e ".[pdf,dev]"
```

Requires Python 3.10+. `requests` and `openpyxl` are core dependencies;
`pypdf` (for the CV ATS-compatibility checker) and `pytest` (for the test
suite) are optional extras.

## Try it

```bash
python examples/demo.py
```

Runs the whole pipeline end-to-end on entirely fictional data (a made-up
candidate, a made-up posting) — integrity check, scoring, registry diff,
tracker build, preference-rule learning, interview prep, and outcome
tracking — and writes real output files to `examples/demo_output/`.

## Run the test suite

```bash
pytest
```

65 tests, no network calls (ATS client tests mock HTTP responses).

## Use it from the CLI

```bash
cv-pipeline check posting.txt --company "Acme" --domain acme.com
cv-pipeline score profile.json posting.json
cv-pipeline registry-poll registry.json fresh_items.json
cv-pipeline prefer-propose preferences.json --threshold 3
cv-pipeline prefer-decide preferences.json <rule_id> --accept
cv-pipeline tracker-build --active active.json --observation observation.json \
  --candidate-name "Jane Doe" --output tracker.xlsx
```

## Use it as an agent skill

**With an agent that supports a skills/instructions directory** (Claude
Code, Cursor, Hermes, etc.): drop `SKILL.md`, `scripts/`, and `references/`
into wherever that tool looks for custom skills, then ask it to run a CV
through the pipeline — it calls the CLI/package above for the mechanical
steps and uses its own judgment for everything that needs real reasoning
(reading a CV, writing query variations, drafting CV prose, deciding
whether a flagged posting is actually a scam).

## What's in here

- **`cv_pipeline/`** — the installable package. `integrity.py` (injection +
  scam checks), `scoring.py` (fit rubric + gates), `registry.py`
  (persistent job registry, diffing, repost detection), `preferences.py`
  (the "learned from you" rule engine), `ats_clients.py` (10+ ATS API
  clients), `tracker.py` (Excel builder), `cv_check.py` (ATS-compatibility
  checker for a drafted CV), `interview_prep.py`, `outcome.py`, `cli.py`.
- **`tests/`** — 65 tests covering every module (HTTP calls mocked, no
  network dependency).
- **`examples/`** — a runnable end-to-end demo on fictional data.
- **`SKILL.md`** — the full 19-step procedure for an AI agent to follow;
  the parts that need real judgment (reading a CV, deciding what's a
  genuine scam vs. a false positive, drafting prose) stay prose on
  purpose — only the mechanical stages became code.
- **`scripts/posting_guard_lite.py`**, **`scripts/scam_check_lite.py`** —
  the original standalone CLI scripts (also available as
  `cv_pipeline.integrity` functions now).
- **`references/`** — methodology notes: ATS API patterns and link-
  verification rules, the scoring rubric, browser-scraping recipes for
  sites without a clean API, an example sector-scoped source list (Saudi
  market), lessons learned across sourcing runs, and CV layout
  replication.

## A note on tool names in SKILL.md

This was built and run inside Hermes, so some steps reference Hermes-
specific tool names (`browser_exec`, `computer_use`, `web_extract`,
`delegate_task`). Translate these to whatever your own agent calls the
equivalent capability:

| Hermes tool | What it actually is | Equivalent in most agent frameworks |
|---|---|---|
| `browser_exec` | Scripted browser automation (navigate, read DOM, run JS) | Playwright/Puppeteer MCP, browser-use, or any headless-browser tool |
| `computer_use` | Real OS-level mouse/keyboard control of an actual desktop browser | Any computer-use/desktop-automation tool |
| `web_extract` | Fetch a URL and return clean readable text | Any URL-fetch/scrape tool |
| `delegate_task` | Spawn parallel sub-agents for independent work | Any agent framework's sub-task/sub-agent spawning |

The actual *techniques* (ATS JSON endpoints, JSON-LD fallback, static-bundle
data extraction, link-verification status-code table, etc.) are tool-
agnostic and work with `curl`/`requests` regardless of which agent runs them.

## What's deliberately *not* in here

No candidate data, no CV content, no company-specific job-search results.
This repo is the reusable process and code only — every actual run
produces its own output files, which stay with whoever ran it and are
never part of this repo. `examples/` uses only fictional data.

## License

MIT — see `LICENSE`.
