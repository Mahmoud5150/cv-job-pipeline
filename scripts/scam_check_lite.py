#!/usr/bin/env python3
"""Lightweight scam-check for job postings, run ALONGSIDE (not instead of)
posting_guard_lite.py's prompt-injection scan. Targets a different threat:
not "this text tries to manipulate the agent", but "this posting is a scam
/ fraud aimed at the candidate" — the dominant failure mode of postings
sourced from Telegram/X channels and informal LinkedIn/X "hiring" posts
rather than a company's own ATS or careers page.

This is a regex/heuristic layer only — it catches the obvious cases. For an
ambiguous posting, SKILL.md step 8b recommends an additional semantic pass
(a model given a written scam-pattern list, asked for a reasoned verdict)
on top of this script, not instead of it.

Advises only; never auto-rejects — a flagged posting still gets shown, the
flag is for the user's/candidate's judgment.

Usage: python scam_check_lite.py < posting.txt
       scam_check(text, company_name=None, company_domain=None) from Python
"""
import re, sys, json

FEE_PATTERNS = [
    r"registration fee", r"processing fee", r"pay(ment)? (is )?required",
    r"refundable deposit", r"training fee", r"visa fee.*(candidate|you)",
    r"\u0631\u0633\u0648\u0645 \u0627\u0634\u062a\u0631\u0627\u0643", # "رسوم اشتراك"
    r"\u062f\u0641\u0639 \u0645\u0628\u0644\u0629?",  # "دفع مبلغ"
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

def scam_check(text: str, company_name: str | None = None,
                company_domain: str | None = None) -> dict:
    """company_domain: the company's REAL confirmed domain (verify once per
    company, cache the result — one search per company, not per posting).
    When given, used as a POSITIVE check ("found on employer-controlled
    domain") rather than the weaker negative "no careers page found" guess.
    """
    findings = {
        "fee_request": [],
        "whatsapp_only": [],
        "pre_interview_sensitive_docs": [],
        "personal_email_domains": [],
        "employer_domain_confirmed": None,
        "no_careers_page_flag": False,
    }
    for pat in FEE_PATTERNS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            findings["fee_request"].append(text[max(0, m.start()-40):m.end()+40])
    for pat in WHATSAPP_ONLY_PATTERNS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            findings["whatsapp_only"].append(text[max(0, m.start()-40):m.end()+40])
    for pat in PRE_INTERVIEW_DOC_PATTERNS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            findings["pre_interview_sensitive_docs"].append(text[max(0, m.start()-40):m.end()+40])
    for m in EMAIL_RE.finditer(text):
        domain = m.group(1).lower()
        if domain in PERSONAL_EMAIL_DOMAINS:
            findings["personal_email_domains"].append(m.group(0))
    # Positive check: does the posting text itself link to the company's
    # OWN confirmed domain? If company_domain is supplied (cached per
    # company, not re-verified per posting), check for it directly.
    if company_domain:
        findings["employer_domain_confirmed"] = company_domain.lower() in text.lower()
        if not findings["employer_domain_confirmed"]:
            findings["no_careers_page_flag"] = True
    elif company_name:
        # Fallback precondition-only check when no verified domain was
        # passed in — NOT a real confirmation, caller must still verify via
        # an actual "<company> careers" search before treating this as real.
        has_own_domain_link = bool(re.search(r"https?://[\w.-]*" +
            re.escape(company_name.split()[0].lower()), text, re.IGNORECASE))
        if not has_own_domain_link:
            findings["no_careers_page_flag"] = True
    flagged = any([findings["fee_request"], findings["whatsapp_only"],
                   findings["pre_interview_sensitive_docs"],
                   findings["personal_email_domains"], findings["no_careers_page_flag"]])
    verdict = "clean" if not flagged else "flagged"
    return {"verdict": verdict, "findings": findings}

if __name__ == "__main__":
    text = sys.stdin.read()
    print(json.dumps(scam_check(text), indent=2))
