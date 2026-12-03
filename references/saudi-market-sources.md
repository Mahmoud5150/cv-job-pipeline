# Saudi market source lists (sector-scoped named-employer sourcing)

Step 3 already says "query a major named employer directly, not just
title+location+skill" (a megacorp's postings often don't surface from a
generic query). This file is the standing list to run that pattern against
for a Saudi-market candidate — treat each bullet group as its own batch of
named-employer queries (`"<company> <role>"`, plus try the ATS-discovery
`site:` operators from `references/ats-api-sourcing.md` per company), not
just the generic board/aggregator searches.

## Tadawul-listed companies
Search "site:tadawul.com.sa" or "Tadawul listed companies list" for the
current roster, then run named-employer queries for the ones in the
candidate's target sector (tech/data/AI roles cluster in banks, telcos, and
industrials — see below — more than in e.g. retail or real-estate Tadawul
constituents).

## PIF portfolio companies and giga-projects
- NEOM
- ROSHN
- Red Sea Global
- Qiddiya
- Diriyah Company

These run their own careers portals (often Oracle Cloud HCM or Workday —
see `references/ats-api-sourcing.md`'s discovery-only ATS section) and are
heavy hirers of data/AI/engineering roles as they build out; a generic
"Saudi Arabia data engineer" query frequently misses them entirely.

## Fintech-specific directories
- **Fintech Saudi directory** (fintechsaudi.com) — lists active Saudi fintech
  companies; cross-reference against the ATS families (several, like Tamara,
  run on Greenhouse/Lever/Workable and are directly queryable).
- **SAMA licensed-fintech list** (the Saudi Central Bank's public register)
  — a fintech can be licensed and still pre-revenue/pre-hiring; check for an
  actual live careers page before counting it as a source, don't just list
  every licensed name as a lead.

## Startup lists
- **MAGNiTT** (magnitt.com) — MENA startup funding/directory data, useful to
  find recently-funded Saudi startups (funding events often precede a hiring
  wave).
- **Wamda** (wamda.com) — similar MENA startup-ecosystem directory/news
  source.
Both are discovery sources (find the company name), not ATS APIs themselves
— once a company name surfaces, go find its actual careers page/ATS.

## Eastern Province industrial majors
- Aramco
- SABIC
- Ma'aden
- Sadara
- SATORP
- Tasnee
- Marafiq

These are the dominant employers for Dammam/Khobar/Dhahran-based roles
specifically — pair with the per-city query breadth in SKILL.md step 3b
rather than only querying them under "Saudi Arabia" broadly. Most run
large custom or Oracle/Workday-style career portals (see the
discovery-only ATS section) with heavy WAF/bot-check — Wayback Machine
`archive.org/wayback/available` fallback is frequently needed for these
specifically (see `blocked-page-recovery` skill).

## Community Telegram channels (informal postings, never become structured listings)
A meaningful share of Saudi internship/co-op/training postings circulate
only as informal Telegram posts (Arabic text, hashtags like
`#تدريب_تعاوني`, forwarded flyers) and never become a structured listing on
any board at all — neither LinkedIn nor the GDP/aggregator sites surface
them. Channels observed carrying this content: `@SALTRAI`,
`@cooptraning_inksa`. Posts in this cluster frequently cross-reference
sibling channels ("للمزيد من الفرص" / "for more opportunities"), so one
found channel is a lead into several more, the same way one ATS hit is a
lead into a company's whole board (step 9c). A third-party site built by
scraping one of these channels (e.g. a GitHub-hosted internship finder) is
itself a signal the Telegram layer exists and is worth checking directly
rather than only secondhand through that site.

## General internship/job aggregators (all-industry, not sector-scoped)
- **Fursati** (internship-coop-finder.vercel.app) — Saudi internship/co-op
  finder; open-source, data embedded in its JS bundle (see
  `sourcing-expansions.md` §14 for the extraction technique and what its
  `applicationLink` data revealed about how Saudi employers actually accept
  applications). General-purpose across all industries — don't force every
  record into a scored shortlist (per SKILL.md 18b), only the tech/AI/data-
  relevant subset.
- **wdeftksa.com** — government/military/city-scoped Saudi job discovery
  site, verified live, not yet run as a sourcing pass.
- **jobs4.net** — Saudi job-news aggregator with an exact start/end date and
  a live status badge per posting; useful as a GDP/graduate-program
  calendar cross-check (see `sourcing-expansions.md` §3), not yet run as a
  sourcing pass.

## Banks and telcos
- SNB (Saudi National Bank)
- Al Rajhi Bank
- SAB (Saudi Awwal Bank)
- Riyad Bank
- stc
- Mobily
- Zain

Banks increasingly run internal AI/data teams (fraud detection, credit
scoring, personalization) and telcos run data/analytics teams at scale —
both sectors are worth a named-employer pass for data/AI/analyst roles even
when the target role title itself ("data engineer") doesn't read as
finance/telecom-specific.
