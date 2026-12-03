# Weighted Fit-Scoring Rubric

Used at the "rank into tiers" step instead of a flat strong/stretch label.
Scores from the posting text and the candidate profile only — no company
research needed at this depth.

## Gates (run before scoring; a FAIL excludes the job from the shortlist)

- **Location:** PASS (in range or remote-eligible) / FAIL (hard relocation
  mismatch, or the posting restricts to a region the candidate isn't in,
  e.g. "LATAM only" for a Saudi-based candidate, or a location with NO
  stated option in the candidate's target country at all — e.g. Cairo-only
  or Amman-only when the candidate wants Saudi) / FLAG (ambiguous
  eligibility, heavy travel, inconsistent location info across sources, a
  remote posting with unconfirmed country eligibility, or a multi-country
  mobility arrangement that DOES include the candidate's target country as
  one option — stays ranked with a visible ⚠). **When the candidate has
  stated a location preference, FAIL only what's confirmed outside it with
  no option in it at all; give the benefit of the doubt to anything merely
  unconfirmed or ambiguous and keep it FLAGged in the list** — don't
  silently strict-filter down to only fully-confirmed matches, that drops
  real leads the candidate would still want to see.
- **Language:** compare each language the posting states as a job condition
  against the candidate's declared languages/levels. Not on the candidate's
  list at all → FAIL, hard exclude. On the list but the posting's bar reads
  higher (e.g. "C2 required" vs. an IELTS 6.0 / ~B2 declared level) → FLAG,
  stays ranked with the gap shown, never silently passed or silently dropped.
  On the list at or below the stated bar → PASS.

## Scored Dimensions (0-100 each)

| Dimension | Weight | 80-100 | 60-79 | 40-59 | 0-39 |
|---|---|---|---|---|---|
| Technical Skills | 30% | Core requirements are primary skills | Most match, 1-2 learnable gaps | Partial match, real upskilling needed | Fundamental mismatch |
| Experience Match | 25% | Direct experience, same domain/role type | Related, transferable skills clear | Adjacent, would need to make the case | Unrelated |
| Behavioral/Culture Fit | 15% | Culture strongly matches preferences | Mixed signals, mostly compatible | Some friction areas | Significant mismatch |
| Career Alignment | 30% | Strongly aligned, clear growth path | Good role, partially aligned | Decent job, doesn't build toward goals | Dead end / backwards step |

**Verdict bands on the full weighted score:** Strong Fit 75+ / Good Fit 60-74
/ Moderate Fit 45-59 / Weak Fit 30-44 / Poor Fit <30.

## Partial scoring when the profile is incomplete

Behavioral Fit and Career Alignment need data a plain CV import never
produces — they require a behavioral-interview or stated career-goals pass.
**Never fabricate those two scores to fill the table.** When only Technical
and Experience are backed by real evidence, compute a partial score instead:

```
partial = (technical*0.30 + experience*0.25) / 0.55
```

Present it explicitly labeled "partial" with the reason (no behavioral/career
data gathered yet), not as a full score. Offer to run the missing interview
if the user wants full-fidelity ranking.

## Experience-bar vs. substance

A short-tenure candidate with unusually large scope (e.g. a 5-month co-op
that shipped a production system with a quantified business win) will still
score low on Experience Match against any posting with a blunt "N+ years"
requirement, even when the qualitative substance is senior-flavored. That is
the rubric working as intended, not a bug to compensate for — note the
pattern to the user (years-gate vs. scope) rather than inflating the score.
Conversely, flag roles where the candidate clears the bar by a wide margin as
"overqualified / below their level," not just as a high score — a fresh-grad
track is a poor fit for someone already shipping production work, even with
a great raw score.
