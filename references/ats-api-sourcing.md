# ATS JSON API sourcing

Most companies that use hiring software (an ATS) expose a free, public,
unauthenticated JSON endpoint that their own careers page calls to render
job listings. Hitting that endpoint directly with `curl`/`urllib` returns
clean structured data with none of the WAF/bot-check friction that direct
career-portal or job-board scraping runs into (Cloudflare challenges,
`browser_exec` navigation timeouts, rate limits). Try these FIRST for any
named employer before spending browser calls on their site or career portal.

You need each company's **board/account slug** — usually the last path
segment of their public careers URL (e.g. `careers.company.com/tamara` ->
slug `tamara`). Guess common slugs (company name, lowercased, with/without
hyphens) and check the HTTP status; a 404 means wrong slug or wrong ATS, not
that the technique failed — try the next ATS/slug combination.

## Universal fallback: JSON-LD `JobPosting` markup

Before falling back to raw page-scraping for an ATS with no clean API
(SuccessFactors, Taleo, or any career page you can't identify), check for
schema.org `JobPosting` structured data — most ATS-rendered job pages embed
it specifically so Google for Jobs can index them, Oracle/SuccessFactors/
Taleo pages included. Implemented as real, tested code in the companion
repo: `cv_pipeline.schema_org.extract_job_postings(html)` — handles a bare
object, a list of objects, or `@graph`-wrapped objects (a raw regex+
`json.loads` on one `<script>` block, the quick version below, misses
pages that wrap the JobPosting under `@graph` alongside other schema
types):

```python
from cv_pipeline.schema_org import extract_job_postings
postings = extract_job_postings(html)  # -> list of normalized dicts
# each: title, company, company_url, location_locality/region/country,
# remote, date_posted, valid_through, employment_type, salary_min/max/
# currency/unit, description, url
```
This gives structured title/company/location/**datePosted**/**validThrough**
without fragile scraping — and `validThrough` in the past is a confirmed-
closed signal for free, cheaper than a live HTTP re-check (see the
close-at-source note under Workday/Oracle below and in SKILL.md step 9d).
Find the job URLs to check via the site's `/sitemap.xml` when you don't have
them already (see the SuccessFactors section).

## Greenhouse

```bash
curl -s "https://boards-api.greenhouse.io/v1/boards/<slug>/jobs"
# one job's full HTML-in-JSON description:
curl -s "https://boards-api.greenhouse.io/v1/boards/<slug>/jobs/<job_id>"
```
Some boards are hosted on `job-boards.eu.greenhouse.io/<slug>/jobs/<id>`
(EU-region) for the human-facing apply page — check which hostname the
company's own "Apply" link uses before writing it into an Apply-Via column;
don't assume the `boards-api` host is also the human apply URL.
`content` field is HTML — strip tags before filing into a posting cache:
`re.sub('<[^>]+>', ' ', content)`. A posting disappearing from this endpoint
(404 on its specific job ID) is a confirmed close — prefer that over
re-checking the human-facing apply page's HTTP status.

## Lever

```bash
curl -s "https://api.lever.co/v0/postings/<slug>?mode=json"
```
Their terms explicitly permit third-party scraping of published postings,
capped at roughly 1 request/second. Same close-at-source rule: a posting ID
missing from this list that was present on a prior poll is a confirmed
close, cheaper and more authoritative than an HTTP recheck on the apply URL.

## Ashby

```bash
curl -s "https://api.ashbyhq.com/posting-api/job-board/<slug>"
```

## Workable

```bash
# full job list for an account:
curl -s "https://apply.workable.com/api/v1/widget/accounts/<account>"
```
The widget endpoint lists jobs but does NOT serve individual job
descriptions at a predictable JSON path. Instead, fetch the human apply page
and follow the redirect — the rendered HTML shell contains a direct link to
a **markdown version** of the same posting:

```bash
curl -sL "https://apply.workable.com/j/<shortcode>" -o page.html
# page.html contains a link like:
#   https://apply.workable.com/<account>/jobs/view/<shortcode>.md
curl -s "https://apply.workable.com/<account>/jobs/view/<shortcode>.md"
```
That `.md` fetch returns the full clean job description as markdown — no
HTML stripping needed, and no JS rendering required.

## SmartRecruiters

```bash
curl -s "https://api.smartrecruiters.com/v1/companies/<Company>/postings?limit=200&offset=<N>"
# single posting (full sections incl. HTML job ad body):
curl -s "https://api.smartrecruiters.com/v1/companies/<Company>/postings/<id>"
```
Large companies (staffing/consulting firms especially) can have 500-1000+
global postings — don't paginate the whole board and filter afterward: the
postings endpoint accepts a server-side `country` query param (ISO
lower-case, e.g. `sa`) that returns only the matching subset in one call,
e.g. `...postings?limit=100&country=sa` — confirmed against a 995-posting
board, returned exactly the 13 Saudi-located postings directly. Only fall
back to paginating with `offset` and filtering client-side on
`location.country` if the `country` param ever returns suspiciously
few/zero results for a company you know has postings there.

## Oracle HCM (Candidate Experience) — CONFIRMED CLEAN API

Validated live against a real employer (ROSHN, Nov 2026) — this is a real
public unauthenticated REST API, not discovery-only:

```bash
# search (swap pod/dc/siteNumber from the employer's own careers URL,
# e.g. .../hcmUI/CandidateExperience/en/sites/CX_1/jobs -> siteNumber=CX_1):
curl -s 'https://<pod>.fa.<dc>.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.secondaryLocations&finder=findReqs;siteNumber=CX_1,keyword=data,limit=25,offset=0,sortBy=POSTING_DATES_DESC'

# detail (Id comes from the search response's requisitionList[].Id):
curl -s 'https://<pod>.fa.<dc>.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder=ById;Id="<id>",siteNumber=CX_1'
```
The detail response includes `ExternalPostedEndDate` — a confirmed-close
date, same free freshness signal as `validThrough` in JSON-LD. Get
`<pod>.fa.<dc>` and `siteNumber` from the employer's own
`*.oraclecloud.com/hcmUI/CandidateExperience/...` careers URL (find it via
`site:oraclecloud.com inurl:CandidateExperience "<company>"`).

## SAP SuccessFactors — no confirmed direct API, sitemap+JSON-LD fallback

No public unauthenticated JSON endpoint confirmed. Instead: the modern
"Recruiting Marketing" career-site product usually publishes a `/sitemap.xml`
listing every live job URL — diff it between runs (new URLs = new postings,
missing URLs = closed) and parse each page's JSON-LD block (see the
universal fallback above) rather than scraping visible page text. The
legacy `career<N>.successfactors.*` page style doesn't reliably expose
sitemap/JSON-LD and needs a headless browser (`browser_exec`) instead.

## Taleo — no confirmed API, headless browser only

No public endpoint or reliable JSON-LD found — use `browser_exec` directly
on `*.taleo.net` career pages. Cross-check: employers on Taleo frequently
mirror the same posting to LinkedIn or Bayt — if a mirror turns up first in
a general search, verify it back against the Taleo source before trusting
it as current (mirrors lag the source on closes).

## iCIMS — CONFIRMED no public API, headless browser only

Multiple independent sources (iCIMS's own developer docs, a dedicated
GitHub scraper project, and a commercial jobs-API aggregator) all
independently confirm iCIMS exposes **no public, keyless job-posting
read API** — only a vendor-integration "Job Portal API" meant for paid
partners, and third-party paid scraping services (Apify, thejobsapi.com)
that exist specifically because there's no free alternative. Each
customer's board lives at `careers-<company>.icims.com` as plain
server-rendered HTML. Relevant to the Saudi market specifically: Riyadh
Air confirmed uses iCIMS (`careers-riyadhair.icims.com`) — for this and
any other iCIMS-hosted employer, go straight to `browser_exec` on the
rendered page (or check for embedded JSON-LD first, same universal
fallback as above) rather than spending time hunting for an API that
doesn't exist.

## Workday

```bash
# search (POST, not GET):
curl -s -X POST 'https://<tenant>.<wdN>.myworkdayjobs.com/wday/cxs/<tenant>/<site>/jobs' \
  -H 'Content-Type: application/json' -H 'User-Agent: Mozilla/5.0' \
  -d '{"appliedFacets":{},"limit":20,"offset":0,"searchText":"data engineer"}'

# detail (externalPath comes from the search response):
curl -s 'https://<tenant>.<wdN>.myworkdayjobs.com/wday/cxs/<tenant>/<site><externalPath>'
```
`<tenant>`/`<wdN>`/`<site>` come from the employer's own careers URL. Page
size is capped around 20 — paginate with `offset`. Location filters need
facet IDs returned in the first response, not free-text. Some tenants
require a browser-like `User-Agent` to avoid a block. **Documented but still
unvalidated against a real Gulf employer tenant in this skill's track
record** — confirm against one known tenant before fully trusting it; if it
works, it slots into the same clean-API tier as Greenhouse/Lever/Oracle.

## Recruitee — CONFIRMED CLEAN API

```bash
curl -s "https://<slug>.recruitee.com/api/offers/"
```
Confirmed live (Nov 2026, against `bunq.recruitee.com`). Keyless, no
per-account token needed. Each offer includes `location`, `city`,
`country_code` (ISO upper-case, e.g. `SA`), `remote`/`hybrid`/`on_site`
booleans, `description`, `requirements`, `careers_url`, `careers_apply_url`,
and `published_at` — note `published_at` is NOT ISO format (`"2026-10-13
10:58:56 UTC"`), replace the space with `T` and strip ` UTC` before
parsing. `<slug>` is the employer's Recruitee subdomain, found via
`site:recruitee.com` search or the company's own "careers" link.

## Pinpoint — CONFIRMED CLEAN API, confirmed live in the Saudi/GCC market

```bash
curl -s "https://<subdomain>.pinpointhq.com/postings.json"
# non-English feed: prefix a locale before the path
curl -s "https://<subdomain>.pinpointhq.com/fr/postings.json"
```
Confirmed live (Nov 2026) against `tabby.pinpointhq.com` — Tabby is a
real GCC fintech (BNPL) with 58 live postings at check time, several
explicitly Riyadh/KSA-located (Senior DevOps Engineer, Senior Risk
Analyst, Vendor Management). This is a genuinely useful ATS for the
Saudi/GCC market specifically, not just a Western-market vendor. Replaces
the deprecated `jobs.json` feed (same host, different response shape —
use `postings.json`). No CORS issues, no auth. Supports
`department_id`/`location_id`/`division_id`/
`structure_custom_group_one_id`/`location_city_state_name` filter params,
comma-separated for multiple values, filters AND together.
`site:pinpointhq.com "Riyadh"` (or any target city) is the discovery query.

## BambooHR — undocumented endpoint, community-confirmed shape, NOT
   independently re-verified against a live tenant here

```bash
curl -s -H "Accept: application/json" "https://<slug>.bamboohr.com/careers/list"
# detail:
curl -s "https://<slug>.bamboohr.com/careers/<id>/detail"
```
BambooHR publishes no official public jobs API — only an authenticated
per-company HRIS API (`api.bamboohr.com/api/gateway.php/<company>/v1/`).
What this is: the undocumented JSON endpoint the company's own
careers-page widget calls client-side, independently described with an
identical shape (`{"result": [...]}` with `id`, `jobOpeningName`,
`location.city`/`location.state`, `departmentLabel`) by three separate
sources (a dedicated GitHub `ats-boards` issue, an ATS-API-reference site
stating it was "verified by actually calling each one, against a real
company," and another job-search project's own written source-detection
rules). **Treat this the same as the Workday endpoint below — a strong,
multiply-corroborated lead, not yet confirmed against a real tenant in
this codebase's own test run.** Confirm against one known BambooHR
company before fully trusting a sourcing pass that depends on it.

## Teamtailor — CONFIRMED CLEAN API (RSS, not JSON)

```bash
curl -s "https://<slug>.teamtailor.com/jobs.rss"
# or, if the company uses a custom careers domain:
curl -s "https://<careers-domain>/jobs.rss"
```
Confirmed live (Nov 2026, multiple Saudi-market hits — BBI, Pasqal, Sanabil
Studio). Earlier guidance in this file treated Teamtailor as discovery-only/
gated — that was wrong for the career-site RSS feed specifically: it's
keyless and public whenever the employer leaves it enabled. Each `<item>`
has `title`, `link`, `pubDate`, HTML-escaped `description`; Teamtailor's own
namespaced fields (`tt:locations`, `tt:department`, `tt:role`) add
location/department/role without a detail call. No pagination parameter —
the feed returns the full current board in one request.

## Breezy HR — CONFIRMED CLEAN API, strong Saudi-market hit rate

```bash
curl -s "https://<slug>.breezy.hr/json"
```
Confirmed live (Nov 2026) and, unusually among the newer platforms added
here, directly surfaced multiple real Saudi/KSA postings via
`site:breezy.hr` search (Avanceon, CSI Global, FAAC Technologies) —
worth trying for the Saudi market specifically, not just as a completeness
check. Returns `id`, `name` (title), `department`, `location` (`city`,
`state`, `country`, `is_remote`), `type`, `published_date`, `url`,
`company.name` — but **no job description in the list endpoint**; fetch
the human `url` page and read its JSON-LD `JobPosting` block (see the
universal fallback above) for requirements text instead of a second API
call.

## Personio — XML feed, keyless

```bash
curl -s "https://<slug>.jobs.personio.de/xml?language=en"
# some tenants are on .personio.com instead of .de — try both
```
`<position>` elements include `id`, `office`, `department`,
`recruitingCategory`, `name`, `employmentType`, `seniority`, `schedule`,
`yearsOfExperience`, `createdAt`, and `jobDescriptions/jobDescription`
(CDATA HTML, one per language). XML only, no JSON option. Job URL pattern:
`<slug>.jobs.personio.de/job/<id>`.

## Rippling ATS

```bash
curl -s "https://ats.rippling.com/api/v2/board/<slug>/jobs?page=1"
```
20 jobs per page, response includes `totalPages` — paginate with `page`.
Thin list (title/department/location/job URL only); fetch the job's own
page and its JSON-LD block for description/requirements.

## Other sources

When you don't already know a company's ATS, run these as Google queries
(swap in the role keyword and target cities/country):

```
(site:boards.greenhouse.io OR site:job-boards.greenhouse.io) ("Saudi" OR "Riyadh")
site:jobs.lever.co ("Riyadh" OR "Saudi Arabia")
site:jobs.ashbyhq.com "Saudi"
site:apply.workable.com ("Riyadh" OR "Dammam" OR "Khobar" OR "Jeddah")
site:jobs.smartrecruiters.com "Saudi"
site:myworkdayjobs.com "Saudi Arabia"
site:oraclecloud.com inurl:CandidateExperience "Saudi"
(site:successfactors.com OR site:successfactors.eu) "Saudi"
site:taleo.net "Saudi"
site:bamboohr.com inurl:careers "Riyadh"
site:pinpointhq.com "Riyadh"
site:icims.com inurl:careers "Riyadh"
site:teamtailor.com "Riyadh"
site:recruitee.com ("Riyadh" OR "Saudi Arabia")
site:breezy.hr ("Riyadh" OR "Saudi Arabia" OR "KSA")
(site:jobs.personio.de OR site:jobs.personio.com) "Saudi"
site:ats.rippling.com "Saudi"
```
The matching result's URL path segment (e.g. `.../boards/<slug>/jobs/...`)
is the slug to plug into the API patterns above. A hit here is also the
trigger for the "pull the whole board" rule in the main SKILL.md — don't
stop at the one matching posting.

## Multi-employer aggregator APIs (not company-specific, no slug needed)

Unlike every ATS above, these three need no per-company lookup at all —
call once, filter the results yourself. All three CONFIRMED LIVE (Dec
2026) and wired into `cv_pipeline/job_boards.py`, not `ats_clients.py`,
since they don't fit the (ats_name, slug) shape:

- **RemoteOK**: `GET remoteok.com/api` — no key, returns every current
  listing in one call. **Strict attribution requirement**: link back to
  the job's RemoteOK URL wherever you display this data, or the API gets
  suspended per their own terms. Skip the first array element — it's a
  legal notice, not a job.
- **Himalayas**: `GET himalayas.app/jobs/api?limit=N&cursor=...` — this
  is NOT the same surface as the himalayas.app website, which IS
  Cloudflare-challenge-gated (see `sourcing-expansions.md` §9's blocked
  list) — don't assume the API is blocked just because the website is.
  No key required (121,000+ jobs at check time); a free key raises rate
  limits. Cursor-based pagination — use the returned `nextCursor`, the
  `offset` param is deprecated.
- **Hacker News "Who is hiring?" monthly thread**: not a job board at
  all, a goldmine anyway — the official `whoishiring` bot account posts
  a new "Ask HN: Who is hiring?" thread every month, and genuinely
  remote-friendly AI/ML roles from startups appear there that never
  touch a conventional board. Query via the official, keyless Algolia HN
  Search API: `search_by_date?tags=story,author_whoishiring` finds the
  latest thread (use the date-sorted endpoint, not the relevance-sorted
  `/search` — it won't reliably surface the newest one), then
  `search?tags=comment,story_<id>&query=<keyword>` searches inside it.
  Confirmed: the Dec 2026 thread had 68 comments matching "AI Engineer"
  alone, several explicitly remote with only a timezone-overlap
  constraint rather than a hard country restriction.

**Also checked and confirmed genuinely free but lower-value for this
market**: **Remotive** (`remotive.com/api/remote-jobs`) is real and
keyless but rate-limited hard (blocked above 2 req/min, provider
*advises* max 4 req/day) with strict attribution/no-republish terms, and
when tested the server-side `category`/`search` filters didn't actually
filter — every call returned the same 12 cached jobs regardless, so
client-side filtering is mandatory if you use it at all. **Arbeitnow**
is real and keyless but Europe/Germany-focused, low Saudi relevance.

**Checked and confirmed NOT public — same tier as iCIMS/Taleo, customer-
auth-only, don't spend time hunting for a free path**: Gem ATS API
(explicitly "Requires Gem ATS to be enabled on your account"), Eightfold
API v2 (customer/partner integration only), Dayforce RESTful Web
Services (admin-integration docs, not a public jobs feed).

## Link verification: interpreting a failed check correctly

When re-checking an Apply Via link before delivery (SKILL.md step 9d), use a
browser-style User-Agent (`curl -sL -A "Mozilla/5.0" -o /dev/null -w
'%{http_code}'`) — a bare curl with no UA gets rate-limited/blocked by some
hosts that resolve fine with one (confirmed on a Foodics posting that
cleared from 429 to 200 on retry with a UA header alone). The status code
means different things and must be labeled accordingly, never collapsed into
a single "broken" bucket:

| Code | Meaning | Label it as |
|---|---|---|
| 404 / 410 | Confirmed dead | "closed/removed" |
| 403 / connection timeout (`000`) | WAF/bot-check blocked the automated request, NOT that the posting is gone (several legitimate boards — Bayt, GulfTalent, Aramco-style portals — 403 plain scripted requests while the page is live) | "could not auto-verify" |
| 429 | Rate-limited | retry once with the UA header and a short delay before concluding anything |
| 302 | Possibly consolidated/expired into a redirect | note it, don't call it confirmed-dead or confirmed-live |

Don't silently drop a link that now fails — flag it with the specific reason
(e.g. "404 as of <date>, likely closed" vs. "403, unverified") rather than
either deleting the row or shipping it unflagged. If a newly-found lead's
only known link is already dead/unconfirmable at discovery time (the one
mirror you found for it 404s and no direct ATS/careers link exists), leave
it out of the scored table entirely and mention it to the user separately
as an unconfirmed lead — never invent a URL or ship a row nobody can act on.

## Other sources worth knowing about (not free/no-signup)

- **Google for Jobs** aggregates most boards/career pages already; SerpApi
  (`engine=google_jobs`) and JSearch (RapidAPI/Apify) expose it, but both
  need a paid API key beyond a small free tier.
- **JobsPipe / Techmap / Revelio Labs / Coresignal** are commercial
  aggregator APIs/datasets, paid.
- **JSON-LD on careers pages**: most ATS-rendered job pages embed a
  `<script type="application/ld+json">` block with `@type: JobPosting` for
  Google's own indexing — a fallback when a company's ATS isn't one of the
  above, reachable via that page's sitemap.xml.
- **python-jobspy** (`pip install python-jobspy`) scrapes LinkedIn/Indeed/
  Glassdoor/Google in one call for personal use, but explicitly runs against
  those sites' terms of service and breaks often as they change layouts —
  weigh that against the free-ATS-API approach above, which is both
  ToS-clean and more stable.
