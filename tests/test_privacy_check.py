import os
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "scripts" / "pre_commit_privacy_check.py"


def _find_working_git() -> str:
    """On some machines (e.g. this repo's own dev sandbox) a PATH-shadowed
    git.exe refuses to be spawned by a plain Popen even though a real git
    install exists elsewhere on PATH or at a well-known location — probe
    candidates and use the first one that actually runs. Not something
    the shipped script needs to care about; purely a test-harness
    robustness fix for an environment-specific PATH ordering quirk."""
    candidates = []
    which = shutil.which("git")
    if which:
        candidates.append(which)
    candidates += [r"C:\Program Files\Git\cmd\git.exe", "git"]
    for candidate in candidates:
        try:
            result = subprocess.run([candidate, "--version"], capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                return candidate
        except OSError:
            continue
    raise RuntimeError("No working git executable found for tests.")


GIT = _find_working_git()
_ENV = {**os.environ, "PATH": os.path.dirname(GIT) + os.pathsep + os.environ.get("PATH", "")}


def _init_repo(tmp_path):
    subprocess.run([GIT, "init", "-q"], cwd=tmp_path, check=True, env=_ENV)
    subprocess.run([GIT, "config", "user.email", "test@example.com"], cwd=tmp_path, check=True, env=_ENV)
    subprocess.run([GIT, "config", "user.name", "Test"], cwd=tmp_path, check=True, env=_ENV)


def _run_check(tmp_path):
    return subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp_path, capture_output=True, text=True, env=_ENV)


def test_blocks_profile_directory(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "CLAUDE.md").write_text("some profile content")
    subprocess.run([GIT, "add", "-A"], cwd=tmp_path, check=True, env=_ENV)

    result = _run_check(tmp_path)
    assert result.returncode == 1
    assert "profile" in result.stderr.lower()


def test_blocks_personal_filename(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "cv.txt").write_text("some cv content")
    subprocess.run([GIT, "add", "-A"], cwd=tmp_path, check=True, env=_ENV)

    result = _run_check(tmp_path)
    assert result.returncode == 1


def test_blocks_real_looking_email(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "notes.txt").write_text("Contact me at real.person@gmail.com for details.")
    subprocess.run([GIT, "add", "-A"], cwd=tmp_path, check=True, env=_ENV)

    result = _run_check(tmp_path)
    assert result.returncode == 1


def test_allows_clean_commit(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "readme.txt").write_text("Nothing sensitive here, just docs.")
    subprocess.run([GIT, "add", "-A"], cwd=tmp_path, check=True, env=_ENV)

    result = _run_check(tmp_path)
    assert result.returncode == 0


def test_allows_fictional_example_email(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "notes.txt").write_text("Example contact: person@example.com")
    subprocess.run([GIT, "add", "-A"], cwd=tmp_path, check=True, env=_ENV)

    result = _run_check(tmp_path)
    assert result.returncode == 0
