#!/usr/bin/env python3
"""Pre-commit privacy guard (closes the gap: nothing stopped a fork of
this repo from accidentally committing a real candidate's profile/CV
data). Mirrors the mshowaikhat/ai-job-search Saudi edition's approach:
refuse any commit that touches a file that looks like real personal data.

Install: copy this file to .git/hooks/pre-commit (or symlink it) and make
it executable. It only inspects files staged in THIS commit — it does not
scan the whole repo history.

Exit code 1 (block the commit) when a staged file:
  - lives under a directory literally named profile/ or similar
    (profile/, candidate_profile/, my_profile/), or
  - is named like a personal data file (cv.*, resume.*, profile.json), or
  - contains an email address pattern (a cheap content-based signal; not
    foolproof, but catches a profile.json/CV text pasted somewhere else).
"""
from __future__ import annotations

import re
import subprocess
import sys

PERSONAL_DIR_PATTERN = re.compile(r"(^|/)(profile|candidate_profile|my_profile)(/|$)", re.IGNORECASE)
PERSONAL_FILENAME_PATTERN = re.compile(r"(^|/)(cv|resume|profile)\.\w+$", re.IGNORECASE)
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")

# Files that are allowed to mention "profile" without being flagged (this
# repo's own example/fictional data and documentation).
ALLOWLIST = {
    "examples/fictional_profile.json",
    "examples/fictional_posting.json",
    "cv_pipeline/profile_extract.py",
    "README.md",
    "SKILL.md",
}


def staged_files() -> list[str]:
    result = subprocess.run(["git", "diff", "--cached", "--name-only"], capture_output=True, text=True)
    return [line for line in result.stdout.splitlines() if line]


def staged_content(path: str) -> str:
    result = subprocess.run(["git", "show", f":{path}"], capture_output=True, text=True)
    return result.stdout


def tracked_files() -> list[str]:
    result = subprocess.run(["git", "ls-files"], capture_output=True, text=True)
    return [line for line in result.stdout.splitlines() if line]


def file_content(path: str) -> str:
    try:
        return open(path, encoding="utf-8", errors="ignore").read()
    except OSError:
        return ""


def check_file(path: str, content_reader=staged_content) -> list[str]:
    if path in ALLOWLIST:
        return []
    reasons = []
    if PERSONAL_DIR_PATTERN.search(path):
        reasons.append(f"'{path}' is under a profile/-style directory — these should be gitignored.")
    if PERSONAL_FILENAME_PATTERN.search(path):
        reasons.append(f"'{path}' is named like a personal CV/profile file.")
    if path.endswith((".py", ".md", ".json", ".txt")):
        content = content_reader(path)
        if EMAIL_PATTERN.search(content) and "example.invalid" not in content and "example.com" not in content:
            reasons.append(f"'{path}' contains what looks like a real email address.")
    return reasons


def main() -> int:
    self_check = "--self-check" in sys.argv
    paths = tracked_files() if self_check else staged_files()
    reader = file_content if self_check else staged_content

    problems = []
    for path in paths:
        problems.extend(check_file(path, content_reader=reader))
    if problems:
        label = "self-check against tracked files" if self_check else "pre-commit check"
        print(f"Privacy {label} found issues:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        print("\nIf this is genuinely fine (e.g. fictional example data), add the "
              "file to ALLOWLIST in this script.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
