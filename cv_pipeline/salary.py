"""Salary benchmarking (closes the gap). Works with any benchmark data the
user supplies (a list of {role, location, percentile_25/50/75}); with no
data, the step is skipped gracefully — same behavior as the friend's
project's salary tool.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class SalaryBenchmark:
    role: str
    location: str
    currency: str
    p25: float
    p50: float
    p75: float


def load_benchmarks(path: str | Path) -> list[SalaryBenchmark]:
    """Expected file shape: a JSON list of
    {"role", "location", "currency", "p25", "p50", "p75"} records."""
    p = Path(path)
    if not p.exists():
        return []
    data = json.loads(p.read_text(encoding="utf-8"))
    return [SalaryBenchmark(**row) for row in data]


def _normalize(text: str) -> str:
    return text.strip().lower()


def lookup_benchmark(benchmarks: list[SalaryBenchmark], role: str, location: str) -> Optional[SalaryBenchmark]:
    """Exact match first, then a role-only match ignoring location (better
    than nothing when no exact location benchmark exists)."""
    role_n, location_n = _normalize(role), _normalize(location)
    for b in benchmarks:
        if _normalize(b.role) == role_n and _normalize(b.location) == location_n:
            return b
    for b in benchmarks:
        if _normalize(b.role) == role_n:
            return b
    return None


def assess_offer(benchmark: Optional[SalaryBenchmark], offered_amount: Optional[float]) -> dict:
    """Returns a plain-language assessment. If there's no benchmark or no
    offer figure, says so explicitly rather than guessing — mirrors the
    'skipped gracefully with no data' behavior."""
    if benchmark is None:
        return {"status": "skipped", "reason": "No matching salary benchmark data available."}
    if offered_amount is None:
        return {"status": "skipped", "reason": "No offer amount given to compare against the benchmark.",
                 "benchmark": benchmark.__dict__}
    if offered_amount < benchmark.p25:
        verdict = "below market (below the 25th percentile)"
    elif offered_amount < benchmark.p50:
        verdict = "below median"
    elif offered_amount <= benchmark.p75:
        verdict = "at or above median, within the typical range"
    else:
        verdict = "above the 75th percentile — strong offer relative to the benchmark"
    return {"status": "assessed", "verdict": verdict, "benchmark": benchmark.__dict__, "offered_amount": offered_amount}
