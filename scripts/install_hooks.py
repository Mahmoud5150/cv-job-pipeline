#!/usr/bin/env python3
"""Installs pre_commit_privacy_check.py as this repo's actual git
pre-commit hook. Run once after cloning: `python scripts/install_hooks.py`
"""
from __future__ import annotations

import shutil
import stat
import subprocess
import sys
from pathlib import Path

HOOK_BODY = """#!/bin/sh
exec python "{script}" "$@"
"""


def main() -> int:
    repo_root = Path(
        subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
    )
    if not repo_root.exists():
        print("Not inside a git repository.", file=sys.stderr)
        return 1

    hooks_dir = repo_root / ".git" / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    script_path = repo_root / "scripts" / "pre_commit_privacy_check.py"
    hook_path = hooks_dir / "pre-commit"

    hook_path.write_text(HOOK_BODY.format(script=script_path.as_posix()), encoding="utf-8")
    hook_path.chmod(hook_path.stat().st_mode | stat.S_IEXEC)
    print(f"Installed pre-commit hook -> {hook_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
