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

167 tests, no network calls (HTTP calls mocked throughout, including the job-board and Firecrawl clients).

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

- **`cv_pipeline/`** — the installable package:
  - `integrity.py` — prompt-injection + scam checks, with digit-substitution/leetspeak evasion detection and an optional raw-HTML CSS-hidden-text checker
  - `scoring.py` — fit rubric + gates, synonym-aware, pluggable semantic scorer hook
  - `registry.py` — persistent job registry, diffing, repost detection
  - `preferences.py` — the "learned from you" rule engine
  - `ats_clients.py` — 12 ATS API clients
  - `schema_org.py` — universal job-posting extraction via schema.org `JobPosting` JSON-LD (the Google-for-Jobs markup), works across almost any career site/ATS vendor that publishes it regardless of which platform sits behind it
  - `job_boards.py` — multi-employer aggregator APIs (RemoteOK, Himalayas browse/search/open-check, HN "Who is hiring?") — no per-company slug needed; Himalayas search is GCC-relevant (`country="SA"` and `worldwide=True` both return real Saudi-eligible remote roles)
  - `firecrawl_search.py` — real web search + full-page scraping in one call (Firecrawl's `/v1/search`), for the `site:` discovery queries that previously needed a separate "hand to a real search tool" step — requires a free API key from most IPs (see note below)
  - `discovery.py` — ATS slug guessing, `site:` discovery-query builder, static-JS-bundle data extraction
  - `profile_extract.py` — heuristic CV text -> structured profile.json extraction
  - `drafting.py` — CV/cover-letter draft + independent-reviewer workflow with a fact-grounding guardrail (pluggable LLM callback — no API key baked in)
  - `company_research.py` — deterministic company-signal extraction + pluggable behavioral-fit scoring hook
  - `pipeline.py` — orchestrates source -> dedupe -> integrity check -> score -> preference-rules -> tracker in one call
  - `salary.py` — salary benchmarking, skipped gracefully with no data
  - `html_report.py` — offline, no-account HTML dashboard
  - `status_sync.py` — infers an outcome status from an already-fetched email's text (Gmail/Notion's own OAuth stays the caller's responsibility — see note below)
  - `cv_check.py` — ATS-compatibility checker for a drafted CV
  - `interview_prep.py`, `outcome.py`, `cli.py`
- **`scripts/pre_commit_privacy_check.py`** + **`scripts/install_hooks.py`** — a git pre-commit hook that refuses to commit anything that looks like real personal/CV data; run `python scripts/install_hooks.py` once after cloning.
- **`.github/workflows/tests.yml`** — runs the test suite on every push/PR across Python 3.10–3.12.
- **`tests/`** — 167 tests covering every module (HTTP calls mocked, no network dependency).
- **`examples/`** — a runnable end-to-end demo on fictional data.
- **`SKILL.md`** — the full 19-step procedure for an AI agent to follow;
  the parts that need real judgment (reading a CV, deciding what's a
  genuine scam vs. a false positive, drafting prose) stay prose on
  purpose — only the mechanical stages became code.
- **`references/`** — methodology notes: ATS API patterns and link-
  verification rules, the scoring rubric, browser-scraping recipes for
  sites without a clean API, an example sector-scoped source list (Saudi
  market), lessons learned across sourcing runs, and CV layout
  replication.

### On Firecrawl specifically

`firecrawl_search.py` wraps Firecrawl's `/v1/search` endpoint, which
combines a real web search with full-page scraping (handles JS-rendered
pages, dynamic apps, and anti-bot proxies internally) in one API call —
this is what `discovery.build_discovery_queries()`'s `site:` queries are
meant to be handed to. Confirmed live: a keyless call from a normal
residential IP works with rate limits; from a cloud/sandboxed/CI IP,
Firecrawl explicitly refuses ("looks like a VPN or proxy") and asks for
a free API key (1000 free credits on signup) — pass it via `api_key=` or
the `FIRECRAWL_API_KEY` env var. `run_discovery_queries()` feeds an
entire discovery-query batch through it in one go.

### On Gmail/Notion sync specifically

`status_sync.py` does the part that's actually ours to build (reading an
email's text and inferring what status it implies). It does **not** call
Gmail's or Notion's API — that needs the user's own OAuth credentials,
which can't be set up or tested from inside this repo. Wire your own
fetch (Gmail API, IMAP, anything) and pass the resulting text in; nothing
here claims to be a finished Gmail/Notion integration.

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
