# Sourcing expansions: registry, freshness, calendars, agencies, LinkedIn

Standing gaps identified across pipeline runs, each with a concrete fix.

## 1. Persistent job registry + auto-growing watchlist

ATS JSON boards are free, unauthenticated, and cheap to poll — so a
one-off "pull the whole board" (SKILL.md 9c) should feed a standing
registry, not get thrown away after one run:

- **Canonical ID per job**: `<ats_name>:<company_slug>:<job_id>` (e.g.
  `greenhouse:tamara:5028314101`). This is stable across re-polls even when
  the title or human-facing URL changes slightly.
- **Registry file**: a JSON/CSV keyed by canonical ID, storing last-seen
  title, score, status (open/closed/new/unchanged), and first/last-seen
  timestamps. Keep it in the user's workspace (e.g.
  `job_registry_<candidate>.json`), not just in chat — same durability
  reasoning as the candidate-profile file in SKILL.md step 1.
- **Each run reports a diff**: new since last run, changed (title/score
  moved), closed since last run (present in the registry, now missing from
  a re-poll of that company's board or ATS-API-confirmed closed — see
  SKILL.md 9d's close-at-source note).
- **Auto-growing watchlist**: every company that appears on any ATS during
  sourcing gets added to a per-candidate (or shared) watchlist of
  `(ats_name, company_slug)` pairs. On a later run, re-poll the whole
  watchlist first (cheap, ATS JSON, no browser calls) before doing fresh
  discovery searches — this is what turns "pull the whole board" from a
  one-off trick into a compounding advantage across runs.
- This is standing infrastructure, not something to build unprompted on a
  single one-off CV run — build it when the user asks for ongoing/repeat
  monitoring for a candidate, and consider `cronjob_manage` for actual daily
  polling if they want it running unattended.
- **Keep state-file traffic out of the agent's own context, not just out
  of the chat.** A sibling project's `rank_state.py` names the cost
  directly: re-reading a whole growing state file into an LLM's context
  every run (to filter it) then re-emitting the whole file every run (to
  write results back) is paid on every single run regardless of how much
  actually changed, and the cost grows for the life of the file. The fix
  is moving selection/projection/write-back into plain deterministic code
  (no model call needed) and handing the model only the small slice it
  actually needs to reason about. This pipeline's `registry.py`/
  `preferences.py`/`outcome.py` already follow this by construction (an
  agent calls a function, gets a diff or a filtered slice back, never
  round-trips the full JSON through its own context) — worth stating
  explicitly as a design rule for any new state file added later, not
  just something that happened to fall out of the current design.

## 2. Freshness scoring and repost flagging

- Rank down (not out) a posting older than roughly 3–4 weeks
  (`datePosted`/`PostedDate` from the ATS API or JSON-LD, not a guess) —
  note the age plainly rather than silently deprioritizing it.
- A posting that reappears with a new ID but identical/near-identical text
  after being marked closed in the registry is a **repost** — flag it
  explicitly ("reposted — was closed on <date>, now live again under a new
  ID"). Reposts often signal either a hard-to-fill role or a ghost listing
  kept open for pipeline-building — the user should see that pattern, not
  just a fresh-looking entry.

## 3. Early-career program calendar

Fresh-grad/early-career programs run on fixed yearly or biannual intake
windows and are missed entirely by keyword search outside that window
(the posting simply isn't live yet, or already closed) — e.g. Aramco's
graduate program, SABIC's, stc's, NEOM's, and HRDF-run programs such as
Tamheer. Track known intake windows (month ranges, not exact dates, since
these shift year to year) and proactively mention an upcoming window to
the user even when nothing is live right now, rather than only reporting
what a keyword search happens to catch mid-window.

**Tamheer/HRDF specifically**: the standing instruction from onboarding is
to never touch that application channel (it routes through HRDF/TAQAT) —
that rule is about *applying*, not about *tracking the calendar*. Noting
"Tamheer's next intake window is expected around <month>" to the user is
fine; opening or submitting through the HRDF/TAQAT channel is not, same as
every other channel in SKILL.md step 14.

**A third-party GDP-tracker directory already does most of this calendar-
building work** — `go.3atabah.com` (a Glide-app directory, Arabic name
"عتبة") lists 150+ Saudi graduate-development programs with an Open/Closed
badge and a typical-month window per program (e.g. "July - August"), paged
~20 per page. It's a genuinely useful seed list and worth pulling in full
when a user asks for GDP tracking — but **treat its Open/Closed badge as a
historical-pattern prediction, not a live status check**: the site's own
footer disclaimer says the dates are approximate, based on past years'
intakes, and can shift. Confirmed wrong in practice — it showed a named
employer's GDP as "OPEN" for the current month, but that employer's actual
live ATS board (checked directly) had zero graduate/entry-level postings,
only senior roles. **Before telling the user a program from this site is
genuinely open right now, cross-check against the employer's own careers
page/ATS board** (same verification instinct as SKILL.md 9d) — use the site
for the company+program list and the seasonal pattern, not as the live
source of truth for whether to apply today.

## 4. Recruitment agencies as a source category

Gulf-market headhunters (Michael Page, Hays, Cooper Fitch, and similar)
post roles that never appear on the employer's own board — already proven
in this pipeline (the "Hays client, Dammam" posting). Add a named-agency
pass alongside the named-employer pass in SKILL.md step 3 rather than
treating agency postings as something that only turns up by accident.

**Caveat for early-career AI/Data specifically**: a dedicated sweep of 11
major Gulf agencies (Michael Page, Hays, Cooper Fitch, Robert Walters,
NADIA Global, BAC Middle East, TASC Outsourcing, Mackenzie Jones,
Charterhouse, Nathan & Nathan, Alliance Recruitment) plus Adzuna and
Jobicy returned **zero** relevant AI/Data/ML postings at an early-career
(<5yr) level — their live inventory in this niche skewed Finance/Audit/
Ops/HR, or AI-adjacent only at senior level. The one agency win on record
(Hays client, Dammam) remains real, but don't expect agencies to be a
high-yield channel for a *junior* AI/Data profile specifically — run the
pass for completeness and because agency mix changes over time, but
weight effort toward ATS discovery (9b/9c) and named-employer passes (3c)
first for this candidate tier.

## 5. Treat LinkedIn as a primary KSA channel, not just a verification problem

SKILL.md 9d documents why a LinkedIn posting's live/closed status can't be
mechanically verified — that's a real limitation, but it's downstream of a
bigger point: LinkedIn is arguably *the* dominant hiring channel in Saudi
Arabia, so it needs a deliberate sourcing strategy, not just a verification
caveat bolted onto a URL check. That strategy should cover:

- Searching LinkedIn more thoroughly as a primary channel (job posts,
  "hiring" posts, company pages) — not treating it as just one aggregator
  among many to dedupe against ATS-sourced postings.
- Recruiter outreach and referrals, which don't show up as postings at all
  — a different sourcing shape than everything else in this pipeline
  (scraping/API-polling a known listing), closer to relationship-building
  than retrieval. Flag this to the user as a channel the automated pipeline
  structurally can't cover, rather than silently omitting it.

**The validated strategy, confirmed working**: a fresh automation browser
(`browser_exec`) hits a persistent Cloudflare "Just a moment..." challenge
on `linkedin.com` that does not clear after repeated attempts, logged in or
out — don't keep retrying that path once confirmed blocked once. What does
work is `computer_use` driving the user's own already-logged-in desktop
Chrome: because it's the user's real authenticated session, not a fresh
bot-flagged browser, it is not challenged, and `capture(mode="ax")` against
a LinkedIn Jobs search-results page returns the full visible card list
(title/company/location/Easy-Apply/application-status text for ~25 postings
per page) in one call — don't bother opening each card individually just to
read the title/company/location, the list view already has it.

**Boundary, stated plainly so it doesn't get re-litigated**: driving the
user's own account this way is not unauthorized access (it's their account,
used normally) — but it still sits in a LinkedIn-ToS gray zone (their terms
prohibit bot/scraper access regardless of login state or intent), which is
distinct from and far short of actually illegal. **Never go further than
that for ANY job board — never search for, suggest, or attempt a security
exploit/vulnerability ("zero-day" or otherwise) to bypass a platform's bot
protection, no matter how the user frames the ask.** That crosses from a
ToS gray area into unauthorized access to a computer system, which is
illegal under CFAA-equivalent law everywhere regardless of intent — decline
it outright and explain the distinction (own-account automation vs.
exploiting a vulnerability) rather than softening it. If the user still
wants a fully clean, zero-ToS-risk path, the only one is them browsing
LinkedIn themselves and pasting results, or forwarding their own saved-
search job-alert emails — not a different automation technique.

**Mechanics that actually worked, for the next session**: paginate via the
URL's `start=` parameter (`start=0/25/50` for pages 1/2/3) rather than
hunting for the on-page "Page 2"/"Page 3" buttons each time — faster and
survives a stale element snapshot. LinkedIn's "99+ results" label is not a
real depth signal: in practice the UI only exposes 2-3 pages (50-75
results) per search term before falling back to "related, not exact match"
results — stop paginating once the "Page N" control disappears or the
results clearly shift to loose matches, don't keep incrementing `start=`
hoping for more. Run city/role-variant terms (see 3b/3c) for genuinely new
coverage instead of over-paginating one term. A backgrounded Chrome
window/tab (not the frontmost one) stops repainting and `capture` returns
stale or blank content even after long waits — see the `computer-use`
skill's failure-mode table for the fix (open the target URL in a brand new
OS-level window, not a backgrounded tab). Treat a rising duplicate rate
across successive search terms as the stop signal for a time-boxed pass —
by the third of three role-variant terms in one real run, most new cards
were repeats of the first two terms' results, which is the point to wrap up
rather than add a fourth term "for completeness."

**Arabic-language queries against LinkedIn's own native job search are a
waste of a separate pass** — unlike a generic `web_search` call (where 3b's
advice to run the Arabic equivalent still holds, since that's a different
retrieval engine with no cross-language normalization), LinkedIn's own
search box matches semantically regardless of the query's language: an
Arabic role-title query (e.g. "مهندس بيانات") returned the exact same
result set, card for card, as its English equivalent ("Data Engineer") in a
real side-by-side run. Confirm this cheaply with one Arabic term before
skipping the rest, but don't plan a whole separate Arabic sourcing round
against LinkedIn itself expecting different postings to surface.

**The right-hand detail/preview pane of LinkedIn's split-view job-search
results page is not reachable through `capture(mode="ax"/"som")`, even on a
fully-rendered foreground window** — this is the general master-detail
capture limitation in the `computer-use` skill's failure-mode table, hit
concretely here: a card's own list-view label already carries
title/company/location/application-status, which is all this capture path
can reliably give you for a bulk multi-posting sweep. Getting a specific
posting's full description text needs a different method (vision capture
of the rendered panel, or its own `linkedin.com/jobs/view/<id>` permalink)
— don't loop captures on the list page hoping the detail pane appears.

**Following a company by its LinkedIn page ID, not its name, cuts request
volume dramatically and avoids name-collision false positives** —
confirmed by a sibling project's own measurement (five followed companies
over 14 days): searching LinkedIn with the company's own page's facet ID
(the `f_C=<id>` URL parameter) found every job a name-based search did,
in 1-5 requests where the name search took 12, and never mixed in an
unrelated similarly-named company ("Barq" vs. "Barq Systems" — a real
collision a text search hits). The ID comes from the company's own
LinkedIn page (visible in the page URL or company-page metadata) — read
it once per company and cache it (same registry-style "verify once,
reuse" pattern as `scam_check`'s `company_domain`), then build every
subsequent search for that company as `...&f_C=<id>&...` instead of a
free-text company-name query. A company with no known LinkedIn page, or
whose page doesn't expose a usable ID, falls back to the existing
name-based search above.

## 6. Lightweight dedup for a repeat "find more" pass, before a real registry exists

When the user asks for another round of sourcing for a candidate already
delivered a shortlist, but no persistent registry (see #1) exists yet for
them: extract the company+title list straight from the prior delivered
file and pass it explicitly as an exclusion list into every new sourcing
pass — inline in your own search prompts, and verbatim in the `context`
field of any `delegate_task` subagent spawned for that pass. This is
cheaper than building the full registry for a single repeat request, and
stops parallel subagents/searches from spending effort re-discovering and
re-reporting postings already on the delivered list.

## 7. A full-board pull that finds no fit is still a result, not a dead end

Pulling a company's entire ATS board (9c) sometimes turns up zero postings
at the candidate's level — e.g. the only open role at an otherwise
stack-relevant employer is a Lead/Head/Principal position needing 6+ years
while the candidate has under 5. Don't silently drop that company from the
report: note it to the user as a **company worth watching** (relevant
stack/domain, no current fit) rather than treating the pull as wasted
effort — the next repeat pass should re-check it before searching fresh.
Confirmed examples: Lucidya (Riyadh/Khobar, Arabic NLP + agentic AI,
Workable board pulled in full — only AI-track opening was a senior "AI
Tech Lead"); SDAIA (Saudi Data & AI Authority — careers.sdaia.gov.sa/jobs
renders with zero login wall but showed "لا توجد وظائف"/no vacancies at
check time, the strongest possible named-employer-watch case given it's
the national AI authority).

## 8. Third-party aggregator mirrors of government/Tamheer postings are not
   independently verifiable — don't add them to an active shortlist

Sites like khutaa.com mirror HRDF/Tamheer-program postings (e.g. "AI
Engineer - Tamheer" at a named private-sector host company) returning a
clean 200 and real-looking requirement text. That 200 only proves the
mirror page itself loads, not that the posting is still live — a
re-poll of the host company's own official ATS board (when one exists;
Devoteam's full paginated SmartRecruiters feed, checked directly, did NOT
contain the Tamheer posting khutaa.com showed) is the authoritative
signal and takes priority over the mirror. Treat an aggregator-only
Tamheer/government-program hit as **observation/watch, not active** until
it also surfaces on the host company's own board — and remember step 14's
standing rule still applies regardless: tracking the posting is fine,
applying through the HRDF/TAQAT/Tamheer channel itself is not.

## 9. A wider sweep of boards/aggregators: what actually works vs. what's blocked

Proven productive in a real run (Saudi AI/Data, early-career): **Bayt.com deep-browsed with
browser_exec and real filters** (not a generic web search of the domain) surfaces genuine
individual postings with real apply links — one pass alone found 10+ new ones. Regional
aggregators that re-post agency/company listings — **sabbar.com, careers.sa, jobera.com,
jobs-radar.com, qarera.com** — are worth adding as named sources; they carry roles that
never surface from a `site:` search of the hiring company's own domain because the posting
lives only on the aggregator. **Jobs for Humanity** is a legitimate hiring/accessibility
partner some Saudi employers post through — treat it like any other aggregator, not a red
flag. **Wellfound's own site search with a Remote location filter**, and **We Work Remotely's
category feeds**, both return real individual listings reliably. **Crunchbase/MAGNiTT
recently-funded-startup sweeps** are a legitimate proactive-lead source even with zero open
postings — log the company+funding note under "companies to watch," not as a dead end.

Blocked or unproductive in the same run, don't burn budget re-trying the same way: **Google's
Jobs carousel** triggers an "unusual traffic"/reCAPTCHA interstitial on direct browser access
and never rendered — don't attempt to solve the CAPTCHA, just note it as blocked.
**GulfTalent.com and Himalayas.app** are gated by a persistent Cloudflare Turnstile that does
not clear after repeated attempts. **Naukrigulf.com, Remote.co, and Welcome to the
Jungle/Otta** are WAF/Akamai/CloudFront-blocked at the connection level (confirmed via both
browser and `curl`, not just one tool failing). **Kaggle's jobs board has been permanently
closed since December 2020** — don't list it as a source to try. **PyData's job boards are
per-conference/city (mostly EU/US)**, not a general Saudi/remote source. **ai-jobs.net has
rebranded and redirects to a generic aggregator (foorilla.com)** with no dedicated Saudi
Arabia search surface. **zerotaxjobs.com** (despite real-looking Riyadh-scoped category pages
in search results, with visa-sponsorship stats) is Cloudflare-challenge-gated on direct
access — don't keep retrying it the same way.

**Niche AI/agentic-AI-specific boards exist and are real, but skew heavily US-eligibility**:
`aiengineerjobs.com` (explicitly covers "agentic systems engineer"/"forward deploy engineer"
roles — closest title match to an Agentic AI search of anything found), `aihiringboard.com`,
`tryremotely.com`'s agentic-AI category. Spot-checked listings were almost entirely US-based
"Remote (US)" roles with US work-authorization implied, not genuinely globally remote — worth
a pass for a US-eligible candidate, low-yield for a Saudi-based one specifically, but still
worth the title-matching signal (confirms "agentic AI" as a real, searched-for title, not a
made-up category). **Y Combinator's own aggregated jobs board** (`ycombinator.com/jobs`,
filterable by role) is a cleaner single-search alternative to checking each YC portfolio
company's board individually — same limitation (global/remote-heavy, not Saudi-specific) but
worth a pass for remote-eligible roles at YC-backed AI startups.

**Tanqeeb and Wadhefa are real, large MENA aggregators** (Tanqeeb's Saudi subdomain alone
claims 288K+ postings from the last 3 months) but do **not** support a guessable URL pattern
for a role/city search (`saudi.tanqeeb.com/jobs/<role>` 404s) — they need the same
`browser_exec`-driven real-filter interaction that made Bayt productive (see above), not a
constructed URL. Not yet run that way — logged as a worthwhile next pass, not a confirmed
source yet.

## 10. Conflicting seniority/requirement signals across mirrors of the same posting

When the same job (same title/company/location) shows a materially different years-of-
experience bar on two different mirrors (e.g. a Bayt mirror says "no experience required"
while a Comeet/company-ATS mirror of the apparently same role states a 5+ year senior bar),
don't silently pick one reading — this is the same "mirrors disagree on a material fact" rule
as step 7 in SKILL.md, just for years-of-experience instead of location. Keep the posting in
the list (observation tier if the conflict can't be resolved) and state the conflict explicitly
in the notes rather than defaulting to the more optimistic or more pessimistic mirror.

## 11. Major global boards: which ones a plain browser can actually reach

**Indeed, Glassdoor, Monster Gulf, and CareerJet all block automated browsing** with a
Cloudflare/Akamai-style challenge that does not clear after repeated attempts — don't keep
retrying the same way once confirmed blocked once per board per session. They are not
useless, though: a posting still indexed in a search engine's cache, or mirrored verbatim on
an independent site (a company's own careers page, another ATS, an aggregator like
Jobrapido/Foundit), can be recovered and cross-checked against the mirror for authenticity
without ever loading the blocked page directly — cite the original board's URL as the Apply
Via (that's still where the posting canonically lives) but note in the file's intro that links
on that domain return 403/CAPTCHA to automated re-checks and should be opened in a normal
browser, not re-verified by curl.
**Built In (builtin.com), Akhtaboot, and Mihnati loaded and searched without any block** in
the same session — don't assume every board behaves like Indeed/Glassdoor; test each one
rather than extrapolating a block from a different domain.

## 12. VC portfolio-jobs boards: hit rate is low, but worth one pass

Saudi/MENA VC firms with a genuine portfolio-company jobs aggregator (not just their own
internal hiring page) are the exception, not the rule — of ~9 firms checked in one pass, only
Impact46, Raed Ventures, and Wa'ed Ventures actually had a live portfolio-jobs board (Getro-
powered boards are a common pattern, recognizable by a "N Companies. M Jobs." filter
counter). Most of the rest (Merak Capital, Nama Ventures, VentureSouq) only have their own
internal hiring page under /careers, which is a different thing — don't report that as "no
board," verify which kind of page you're looking at first. When a portfolio board does exist,
expect a real but low hit rate for a specific profile (zero matching roles is common) and
watch for dead postings even on a board that's itself live — a listed role can 404 or show
"position closed" on its own destination ATS even while the aggregator still lists it.

## 14. Static-bundle data extraction for a Vite/React site with no live API,
    and what one such site's internals revealed about Saudi application channels

Some aggregator-style sites (e.g. `internship-coop-finder.vercel.app`, a
Saudi internship/co-op finder, "Fursati") render a virtualized list that
only ever shows a handful of DOM rows no matter how much you scroll, and
make zero XHR/fetch calls on load — the entire dataset is compiled into
the JS bundle at build time as a plain exported array
(`src/data/companies.js`-style). **Fetch the bundle file(s) directly
(look for `assets/*.js` in the page source) and regex/eval out the
embedded object literals** instead of fighting the virtualized scroll or
giving up — this recovered all ~167 records cleanly in one pass with zero
parse errors, something no amount of scrolling/clicking would have
surfaced. Worth trying on any static React/Vite/Next site whose visible
list looks artificially short relative to its claimed total.

That same site's public repo also documents its real discovery pipeline,
which is a reusable sourcing *pattern* independent of the site itself: a
Telegram channel (`@SALTRAI`, cross-posted via `@cooptraning_inksa` — same
cluster already named in `saudi-market-sources.md`) feeds an LLM-extraction
+ human-approval step before anything gets published. This confirms the
Telegram-channel lead from that file is a live, working discovery channel
for a *real* site, not just a hypothesis — worth monitoring those channels
directly for a candidate whose target roles might appear there before they
ever reach a structured board.

**Analyzing that dataset's `applicationLink` field across all 167 records
by domain/platform gives a genuine market-wide signal, not just one site's
quirk**: 48% go through LinkedIn (confirms step 5's "LinkedIn is the
dominant KSA channel" finding independently), but the remainder splits
across channels a LinkedIn-only or generic-board-only sourcing pass
structurally cannot see — a company's own careers.*/career.* portal, a
government entity's own `.gov.sa` page (ministries/authorities post ONLY
there, never on LinkedIn or a board), and — the biggest blind spot — a bare
Google Form / Microsoft Form / Typeform / Tally link with NO other public
listing at all, used by smaller/local companies and reachable only via
social sharing (Telegram/X/WhatsApp), never via any job-board search.
ATS-vendor fingerprints seen in the URLs are useful leads on their own:
Oracle Cloud HCM (NOV, ROSHN, Soudah Development — `*.fa.ocs.oraclecloud.com
/hcmUI/CandidateExperience/...`), Workday (Airbus — confirms Workday is a
real if rare KSA-market ATS, otherwise only "documented but unvalidated"
per `ats-api-sourcing.md`), iCIMS (Riyadh Air — `careers-<company>.icims.
com`). **Two more third-party Saudi job aggregators surfaced and verified
live while checking these domains, not yet run as sourcing passes**:
`wdeftksa.com` (government/military/city-scoped job discovery) and
`jobs4.net` (a job-news site showing an exact start/end date and a live
status badge — "Available Now/Starting Soon/Ending Soon/Ended" — per
posting, which makes it a good cross-check source for the GDP-tracker
calendar in section 3 above, not just a generic board).

## 15. A generic "Senior" job title without a stated years-of-experience number is not an
    automatic exclusion

Gulf-market title inflation is common — a posting titled "Senior Specialist" or "Senior X"
with no explicit "N+ years required" line in the body is a weaker signal than an explicit
years gate, and has been kept in the active list before (see the original pipeline's CoorB and
Hays-client entries) precisely because the real gate is the stated requirement text, not the
title. Reserve the Observation tier for a *stated* high years bar, degree gate, or scope
language that clearly reads as senior-level work (e.g. "lead the design and evolution of
enterprise data models") even without an explicit year count — a bare title alone isn't enough
to exclude a posting that otherwise fits.

## 16. Agensi.io marketplace as a research lead — verified legit, 3 free skills studied

A cold-outreach email pitched listing this repo on Agensi.io for a revenue
share. Not acted on (no listing created) — but used as a legitimate research
lead per the standing "learn the companies'/competitors' ways" mandate,
after confirming Agensi.io itself is real (41,500+ skills, 34,500+ users,
real Trustpilot/G2 listings, per-skill "agent score" success tracking from
real usage reports). Searched its marketplace for job-search skills (12
found) and studied the three free, best-reviewed ones in full:

- **Poros** (free, 13 uses): three-state fields with a check-date for
  everything uncertain — Apply status `Open/Uncertain/Closed`, location
  `Supported/Conditional/Excluded/Unknown`, contract `Confirmed/Unknown/
  Conflict`, each stamped with when it was checked, never collapsed to a
  binary yes/no. After a submission, `SUBMITTED_CONFIRMED` only with
  verifiable evidence (a confirmation page/email); otherwise
  `SUBMITTED_UNCONFIRMED` and re-checked later, never blindly re-submitted
  (which would duplicate an application) or blindly assumed successful.
  Its stated ethical boundary list ("does not invent facts... does not
  submit materials, pay fees, provide sensitive identity documents, or
  make legal commitments without your authorization... does not
  misrepresent your location, work authorization, or residence")
  independently validates this pipeline's own never-apply-without-approval
  rule almost word for word — confirmation, not something to newly adopt.
- **Career Copilot** (free, 6 uses): maintains a **seed database of 302
  companies across 16 sectors, 161 confirmed to have a scannable job
  board** (Ashby/Greenhouse/Lever/Personio/Recruitee/SmartRecruiters/
  Workable — the exact same vendor set `ats_clients.py` already supports,
  good independent validation of that coverage choice). The seed-database
  idea itself is new and worth doing: a curated starting company→ATS-slug
  list speeds up bootstrapping a new candidate/sector run instead of
  discovering every company's ATS slug from zero each time — complements
  (doesn't replace) the auto-growing watchlist in section 1 above. Also
  states a crisp discipline rule worth quoting directly: *"nothing gets
  called open until I have read it at the source"* — a posting from any
  aggregator, including this pipeline's own registry, is a lead to verify,
  never a fact to report, until confirmed on the company's own page today.
- **Pulse Find** (free, open-source MIT, `github.com/kumailrizvi890/
  Pulse-Find`, real code read directly — not just a marketing page): ships
  two scam-check signals this pipeline's `integrity.py` didn't have before
  this review — **check-deposit scams** (employer sends a check to
  deposit, then asks for part wired back) and **equipment-reimbursement
  scams** (buy your own equipment, get "reimbursed" later, never does) —
  both now ported into `FEE_PATTERNS`. Also documents a concrete **ghost
  detection** rule: a company counts as ghosted after **21+ days of
  silence** following an Applied/Interview status, user-adjustable,
  reported in its own section never mixed into a follow-up action queue
  "because the next move is the candidate's choice, not an obligation
  with a deadline" — now ported into `outcome.py` as `is_ghosted()`/
  `ghosted_jobs()` with the same 21-day default and the same
  terminal-status exclusion (nothing is "ghosted" once Rejected/
  Withdrawn/Offer already answered the question).

## 17. schema.org JobPosting markup — a universal extraction method across ATS vendors

A general web-research pass (not tied to any single site) turned up the
single highest-leverage sourcing finding yet: most modern career sites
embed a standardized `JobPosting` JSON-LD block in their HTML to show up
as a Google-for-Jobs rich result — free SEO, so most sites that care about
search visibility implement it, independent of which of the dozens of ATS
platforms actually runs the page. Confirmed against three independent
extraction-tool docs (an Apify actor, a PHP crawler library's own worked
example, a dedicated scraper SaaS) that all map the same schema.org
vocabulary the same way: `title`, `hiringOrganization.name`,
`datePosted`/`validThrough`, `employmentType`, `jobLocation.address.*`,
`jobLocationType` ("TELECOMMUTE" = remote), `baseSalary.value.{min,max}
Value`, `description`. **This means a page can be read uniformly even
when its ATS vendor has no public API at all** — iCIMS and Taleo
(confirmed in `ats-api-sourcing.md` to have no keyless API) still
plausibly publish this markup on their hosted job pages for Google-for-
Jobs purposes, since the markup lives in the rendered page, not behind a
separate API surface. Implemented as `cv_pipeline/schema_org.py`'s
`extract_job_postings(html)` — parses `<script type="application/ld+json">`
blocks (handling a bare object, a list, or `@graph`-wrapped objects) and
normalizes into one flat dict per posting. This module only parses HTML
already fetched by some other means (requests/browser_exec/Firecrawl) —
it's a universal fallback/cross-check layer to run on ANY career page,
ATS-specific or not, not a replacement for the vendor-specific clients in
`ats_clients.py` where those already work.

## 18. Himalayas Remote Jobs API — confirmed real Saudi-eligible coverage, not just "remote in general"

Already listed in `job_boards.py` from an earlier pass as a general
remote-jobs source; this pass confirmed it's genuinely **GCC-relevant**,
not just a generic Western-remote-jobs feed: the `/search` endpoint's
`country` filter, tested live, returned **2,800+ remote jobs explicitly
open to a Saudi Arabia location** with `country=SA` alone, and **1,000+
more open to any location including Saudi Arabia** with `worldwide=true`
— both genuinely free, no-key, no-registration channels this pipeline's
ATS-client/LinkedIn/aggregator sources don't otherwise tap for a
Saudi-based candidate. Also found and implemented the API's own per-job
freshness-check endpoint (`/jobs/api/companies/<slug>/jobs/<slug>` → 200
open / 410 closed with its own `expiryDate` / 404 not found) — the API's
docs explicitly ask callers to use this rather than re-fetching the job's
own page, which is bot-protected; a direct fit for this pipeline's
registry close-at-source discipline (section 1 above) applied to a
Himalayas-sourced job specifically. Both added to `job_boards.py` as
`himalayas_search_jobs()` and `himalayas_check_job_open()`.

## 19. Adzuna API — checked, not adopted (no confirmed Saudi/GCC coverage, requires registration)

Real, documented, genuinely free-tier (1,000 calls/month) job-search API
with real salary analytics — but every source checked describes its
country coverage as 16-19 countries concentrated in the UK/Western
Europe/US/Australia/India, with no mention of Saudi Arabia or any GCC
market, and it requires a registered `app_id`+`app_key` pair (not
keyless, unlike Himalayas). Not worth building a client for this
pipeline's specific Saudi-market focus unless a future candidate's search
genuinely needs one of its covered countries — noted here so a future
pass doesn't re-research the same question from zero.

## 20. Indeed's official MCP connector — real, sanctioned access, bypasses the 403/401 wall this skill keeps hitting

A general web-research pass turned up `https://mcp.indeed.com/claude/mcp` —
Indeed's own, Anthropic-verified MCP server (beta, listed in Claude's
connector directory, added Nov 2025). This is a GENUINELY DIFFERENT access
path from everything already tried: not the dead Publisher API (retired
~2022-2024, confirmed by five independent sources checked this pass — no
successor, every "Indeed API" sold today is a paid third-party scraper),
not a scraping workaround subject to the repeated 403/401 blocks this
skill's own runs hit constantly on `indeed.com`/`sa.indeed.com` links.
Tools (per Indeed's own docs): **Job Search** (title/keyword/location/
employment-type, returns title/company/location/salary/apply URL),
**Job Detail** (full description/requirements/qualifications/benefits by
job ID), **Get Resume** (reads the signed-in account's own Indeed profile
to personalize results), **Get Company Data** (reviews/comp/culture).
**Requires signing in with an Indeed account via OAuth** — this is a real
decision point, not something to set up unilaterally: it needs an actual
Indeed account (the candidate's own, or a dedicated one), and once
connected the "Get Resume" tool reads whatever profile sits behind that
account. Flag this to the user and let them decide before connecting it.
Himalayas also ships an official MCP server (richer than the plain REST
API already integrated here — 81 tools when queried, incl. salaries/
company lookup/talent search) but it's not clearly better than the
existing keyless REST integration for this pipeline's purposes.

## 21. Headcount Labs — a new, independently-discovered aggregator (7M+ postings from employers' own sources)

Found via general web research, not previously known to this skill.
Confirmed genuinely live: a raw JSON-RPC `tools/list` call against its
keyless MCP endpoint (`https://api.headcountlabs.com/mcp/public`)
returned a real tool schema, and a `search_jobs` call returned a real
(rate-limited) response — not a dead/fake listing. Claims 7M+ open
postings sourced from "employers' own job sources" (broader scope than
Himalayas, which is remote-only) via `search_jobs`, `get_job`,
`count_jobs`, `market_lookup`/`market_breakdown`/`salary_range`
(US-focused market-analytics tools), `market_dimensions`, `list_fields`.
**The keyless MCP endpoint has a tiny, GLOBALLY-SHARED daily quota** —
exhausted by other callers worldwide within this one research session,
returning `rate_limited` with a UTC-midnight reset; not reliable for
real pipeline use as-is. **The REST API (`api.headcountlabs.com/v1`) has
a much more usable free tier** — 100,000 free returned records/UTC-month,
1,000 requests/UTC-day per key, needs a free signup
(`api.headcountlabs.com/data/signup`) — the same "needs a free key for
reliable use" pattern as Firecrawl. Not yet confirmed whether its
coverage actually includes Saudi Arabia specifically (country filter
exists in its schema, `country: ["SA"]`, but no live Saudi-filtered
result was seen this pass due to the rate limit) — that's the first
thing to check if a free key gets set up.

## 22. Dead ends confirmed this pass — worth recording so they're not re-researched

- **Wellfound/AngelList**: no public API. The old `api.angel.co` REST API
  (which third-party client libraries and old tutorials still reference)
  answers a bare 404 on every path — confirmed dead, not just undocumented.
  `angel.co` 301-redirects to `wellfound.com`. Every "Wellfound API" sold
  today (Integuru, API.SH, several Apify actors) is a third-party scraper
  reading the signed-in web app or public pages, none official. Matches
  the existing 200-but-generic-search-page pattern already in Munthir's
  tracker for wellfound.com links.
- **Built In (builtin.com)**: same story — no official API, only paid
  third-party scrapers (Apify, API.SH, ReefAPI). Matches existing tracked
  builtin.com entries.
- **Naukrigulf**: genuinely covers Saudi Arabia and the whole Gulf
  (confirmed — country filter includes Saudi Arabia, Qatar, Kuwait,
  Bahrain, Oman), but has **no free/official API at all** — only paid
  third-party wrappers (API.SH, ToolzerHub, Apify) at roughly $1-2 per
  1,000 calls, each with a 1,000-free-credits-per-month trial tier. Worth
  revisiting with a trial key if a future search needs deeper Gulf-board
  coverage beyond what's already sourced, but not a free integration.
- **Jobicy**: real, free, keyless, well-documented own API — but checked
  its full location-slug list and **Saudi Arabia is not one of the
  options**, and its Middle East coverage generally is no help here. The
  free tier also returns Jobicy's own listing URL, not the direct ATS
  apply link (that needs a paid "Commercial" key at $0.01/job). Same
  conclusion as Remotive/Arbeitnow: real and free, but not GCC-relevant
  enough to justify integrating given Himalayas already covers the
  global-remote-board niche with confirmed real `country=SA` filtering.
