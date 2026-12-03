"""cv_pipeline: the CV-to-job-matching pipeline as runnable code.

Modules:
  integrity       — prompt-injection + scam checks on posting text
  scoring         — weighted fit rubric with location/language gates
  registry        — persistent job registry, diffing, repost detection
  preferences     — "Learned from you" rule proposal/acceptance engine
  ats_clients     — ATS JSON/XML/RSS API clients (Greenhouse, Lever, ...)
  tracker         — Excel tracker builder
  cv_check        — ATS-compatibility check on a drafted CV
  interview_prep  — prep pack + mock-interview question generation
  outcome         — status tracking, material archiving, follow-up drafts
"""
from __future__ import annotations

__version__ = "0.1.0"
