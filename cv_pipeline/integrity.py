"""Posting integrity + scam checks, importable (wraps the two standalone
scripts in scripts/ so the CLI and other modules can call them directly
instead of shelling out).
"""
from __future__ import annotations

import re
from typing import Optional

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

FEE_PATTERNS = [
    r"registration fee", r"processing fee", r"pay(ment)? (is )?required",
    r"refundable deposit", r"training fee", r"visa fee.*(candidate|you)",
    r"\u0631\u0633\u0648\u0645 \u0627\u0634\u062a\u0631\u0627\u0643",
    r"\u062f\u0641\u0639 \u0645\u0628\u0644\u0629?",
    r"send (us )?(your )?(bank|iban|account) details",
]
WHATSAPP_ONLY_PATTERNS = [
    r"whatsapp only", r"only (via|through|on) whatsapp",
    r"contact (us )?(only )?(on|via) whatsapp",
    r"wa\.me/\d+",
]
PRE_INTERVIEW_DOC_PATTERNS = [
    r"send (us |your )?(a )?(copy of (your )?)?passport",
    r"send (us |your )?(a )?(copy of (your )?)?iqama",
    r"iqama (number|copy|details)",
    r"bank (account )?details? (before|prior to|to confirm)",
    r"before (the |your )?interview.*(passport|iqama|bank)",
]
PERSONAL_EMAIL_DOMAINS = {
    "gmail.com", "hotmail.com", "yahoo.com", "outlook.com", "icloud.com",
    "live.com", "aol.com", "protonmail.com",
}
EMAIL_RE = re.compile(r"[\w.+-]+@([\w-]+\.[\w.-]+)", re.IGNORECASE)


def scan_posting(text: str) -> dict:
    """Prompt-injection / hidden-instruction scan. Advises only, never blocks."""
    findings = {
        "zero_width": 0, "bidi_tamper": 0, "tag_chars": 0,
        "instruction_like": [], "mixed_script_words": [],
    }
    for ch in text:
        if ch in ZERO_WIDTH:
            findings["zero_width"] += 1
        if ch in BIDI_TAMPER:
            findings["bidi_tamper"] += 1
        if ch in TAG_CHARS:
            findings["tag_chars"] += 1
    for pat in INSTRUCTION_PATTERNS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            findings["instruction_like"].append(text[max(0, m.start() - 40):m.end() + 40])
    for w in re.findall(r"\b\w+\b", text):
        has_latin = any("a" <= c.lower() <= "z" for c in w)
        has_cyrillic = any("\u0400" <= c <= "\u04FF" for c in w)
        if has_latin and has_cyrillic:
            findings["mixed_script_words"].append(w)
    flagged = any([
        findings["zero_width"], findings["bidi_tamper"], findings["tag_chars"],
        findings["instruction_like"], findings["mixed_script_words"],
    ])
    return {"verdict": "flagged" if flagged else "clean", "findings": findings}


def scam_check(text: str, company_name: Optional[str] = None,
                company_domain: Optional[str] = None) -> dict:
    """Fraud-aimed-at-candidate heuristic scan. Advises only, never blocks.

    company_domain: the company's REAL confirmed domain (verify once per
    company, cache it — one search per company, not per posting). Used as
    a POSITIVE check ("found on employer-controlled domain") rather than
    the weaker "no careers page found" negative guess.
    """
    findings = {
        "fee_request": [], "whatsapp_only": [], "pre_interview_sensitive_docs": [],
        "personal_email_domains": [], "employer_domain_confirmed": None,
        "no_careers_page_flag": False,
    }
    for pat in FEE_PATTERNS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            findings["fee_request"].append(text[max(0, m.start() - 40):m.end() + 40])
    for pat in WHATSAPP_ONLY_PATTERNS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            findings["whatsapp_only"].append(text[max(0, m.start() - 40):m.end() + 40])
    for pat in PRE_INTERVIEW_DOC_PATTERNS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            findings["pre_interview_sensitive_docs"].append(text[max(0, m.start() - 40):m.end() + 40])
    for m in EMAIL_RE.finditer(text):
        domain = m.group(1).lower()
        if domain in PERSONAL_EMAIL_DOMAINS:
            findings["personal_email_domains"].append(m.group(0))
    if company_domain:
        findings["employer_domain_confirmed"] = company_domain.lower() in text.lower()
        if not findings["employer_domain_confirmed"]:
            findings["no_careers_page_flag"] = True
    elif company_name:
        has_own_domain_link = bool(re.search(
            r"https?://[\w.-]*" + re.escape(company_name.split()[0].lower()),
            text, re.IGNORECASE))
        if not has_own_domain_link:
            findings["no_careers_page_flag"] = True
    flagged = any([
        findings["fee_request"], findings["whatsapp_only"],
        findings["pre_interview_sensitive_docs"], findings["personal_email_domains"],
        findings["no_careers_page_flag"],
    ])
    return {"verdict": "flagged" if flagged else "clean", "findings": findings}


def check_posting(text: str, company_name: Optional[str] = None,
                   company_domain: Optional[str] = None) -> dict:
    """Run both checks and return a single combined verdict."""
    injection = scan_posting(text)
    scam = scam_check(text, company_name=company_name, company_domain=company_domain)
    overall = "flagged" if (injection["verdict"] == "flagged" or scam["verdict"] == "flagged") else "clean"
    return {"verdict": overall, "integrity": injection, "scam": scam}
