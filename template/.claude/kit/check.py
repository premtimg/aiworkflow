"""Runs the test commands from .claude/kit.json on the committed state and remembers the result for exactly this commit.

    python .claude/kit/check.py
    python .claude/kit/check.py --first "npm test"    fills in the test command, only while none is set

merge.py reads the result when GitHub has no test run. It runs what is checked out here, so look at a stranger's code first.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from guard import config  # noqa: E402


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", check=True).stdout.strip()


def result_file(commit: str) -> Path:
    return Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")) / "workflow-kit" / f"{commit}.json"


def first(file: Path, command: str) -> int:
    """The AI may set the first test command, but not change one: that would be a way to an easier test."""
    settings = json.loads(file.read_text(encoding="utf-8"))
    if settings.get("checks"):
        print("There is a test command already. Only the owner changes it, in .claude/kit.json")
        return 1
    file.write_text(json.dumps({**settings, "checks": [command]}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Test command set: {command}")
    return 0


def main() -> int:
    top = git("rev-parse", "--show-toplevel")
    if sys.argv[1:2] == ["--first"] and len(sys.argv) == 3:
        return first(Path(top) / ".claude" / "kit.json", sys.argv[2])
    checks = config(Path(top)).get("checks") or []
    if not checks:
        print('RESULT FAIL: no commands under "checks" in .claude/kit.json')
        return 1
    if git("status", "--porcelain"):
        print("RESULT FAIL: there are changes that are not committed, so the result would belong to no commit")
        return 1
    commit, passed = git("rev-parse", "HEAD"), True
    for command in checks:
        print(f"== {command}", flush=True)
        began = time.time()
        code = subprocess.run(command, shell=True, cwd=top, stdin=subprocess.DEVNULL).returncode
        print(f"-- exit {code} after {time.time() - began:.0f} s", flush=True)
        passed = passed and code == 0
    file = result_file(commit)
    file.parent.mkdir(exist_ok=True)
    file.write_text(json.dumps({"commit": commit, "checks": checks, "passed": passed, "at": time.strftime("%Y-%m-%d %H:%M")}), encoding="utf-8")
    print(f"RESULT {'PASS' if passed else 'FAIL'} on {commit[:8]}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
