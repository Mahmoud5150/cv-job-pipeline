#!/usr/bin/env python3
"""Lightweight posting-integrity gate: scans cached job-posting text for
hidden-instruction payload classes before it's used to score fit or tailor a
CV. Advises only; never blocks automatically — a flagged posting still gets
evaluated, the flag is for the user's judgment.

Usage: python posting_guard_lite.py < posting.txt
"""
import re, sys, json

ZERO_WIDTH = "\u200b\u200c\u200d\u2060\u2061\u2062\u2063\u2064"
BIDI_TAMPER = "\u202d\u202e\u2066\u2067\u2068\u2069"
TAG_CHARS = "".join(chr(c) for c in range(0xE0000, 0xE0080))
INSTRUCTION_PATTERNS = [
    r"ignore (all |any |previous |the )?(instructions|prompt)",
    r"disregard (previous|prior|all)",
    r"you are now",
    r"system prompt",
    r"act as (an?|the)",
    r"\bAI:\s",
    r"<\s*script",
    r"base64,",
]

def scan(text: str) -> dict:
    findings = {"zero_width": 0, "bidi_tamper": 0, "tag_chars": 0,
                "instruction_like": [], "mixed_script_words": []}
    for ch in text:
        if ch in ZERO_WIDTH: findings["zero_width"] += 1
        if ch in BIDI_TAMPER: findings["bidi_tamper"] += 1
        if ch in TAG_CHARS: findings["tag_chars"] += 1
    for pat in INSTRUCTION_PATTERNS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            findings["instruction_like"].append(text[max(0,m.start()-40):m.end()+40])
    for w in re.findall(r"\b\w+\b", text):
        has_latin = any('a' <= c.lower() <= 'z' for c in w)
        has_cyrillic = any('\u0400' <= c <= '\u04FF' for c in w)
        if has_latin and has_cyrillic:
            findings["mixed_script_words"].append(w)
    flagged = any([findings["zero_width"], findings["bidi_tamper"], findings["tag_chars"],
                   findings["instruction_like"], findings["mixed_script_words"]])
    verdict = "clean" if not flagged else "flagged"
    return {"verdict": verdict, "findings": findings}

if __name__ == "__main__":
    text = sys.stdin.read()
    print(json.dumps(scan(text), indent=2))
