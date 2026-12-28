"""Test lock: a helper may not change the tests the main chat wrote.

    python .claude/kit/test_lock.py lock tests/test_x.py tests/shop   # before the helper starts
    python .claude/kit/test_lock.py check                                    # after it ends, also for other AIs
    python .claude/kit/test_lock.py unlock

`lock` stores a fingerprint of each file outside the repo. As a hook it blocks a helper's Edit or Write on a locked file and
its calls of this script, and after each of its shell commands compares the fingerprints, so it does not matter how a file was
changed. `check` also compares what is staged and committed.
The main chat is never blocked, and without a lock nothing is.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import subprocess
import sys
from pathlib import Path

LOCKS = Path.home() / ".claude" / "test-locks"


def worktree(start: Path) -> Path | None:
    return next((folder for folder in (start, *start.parents) if (folder / ".git").exists()), None)


def lock_file(root: Path) -> Path:
    return LOCKS / (re.sub(r"[^\w.-]+", "_", str(root).lower()) + ".json")


def digest(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()  # line endings do not count: git may rewrite them


def fingerprint(path: Path) -> str:
    return digest(path.read_bytes()) if path.is_file() else "missing"


def changed_in_git(root: Path) -> list[str]:
    """Locked files that differ in the index or in the last commit. A file git does not know yet is not a change."""
    bad = []
    for name, known in load(root).items():
        for place in ("", "HEAD"):
            shown = subprocess.run(["git", "show", f"{place}:{name}"], cwd=root, stdin=subprocess.DEVNULL,
                                   capture_output=True, timeout=20)
            if shown.returncode == 0 and digest(shown.stdout) != known:
                bad.append(f"{name} ({'committed' if place else 'staged'})")
    return bad


def newly_changed(root: Path) -> list[str]:
    """Changes not reported yet, so a helper is told once and can then look at the file and put it back."""
    seen_file = lock_file(root).with_suffix(".reported")
    seen = json.loads(seen_file.read_text(encoding="utf-8")) if seen_file.is_file() else {}
    now = {name: fingerprint(root / name) for name in changed(root)}
    if now != seen and lock_file(root).is_file():
        seen_file.write_text(json.dumps(now), encoding="utf-8")
    return [name for name, value in now.items() if seen.get(name) != value]


def load(root: Path | None) -> dict[str, str]:
    file = lock_file(root) if root else None
    return json.loads(file.read_text(encoding="utf-8")) if file and file.is_file() else {}


def changed(root: Path) -> list[str]:
    return [name for name, known in load(root).items() if fingerprint(root / name) != known]


def hook_reason(event: dict) -> str | None:
    if not event.get("agent_id"):
        return None
    cwd = Path(event.get("cwd") or ".").resolve()
    tool_input = event.get("tool_input") or {}
    if path := tool_input.get("file_path") or tool_input.get("notebook_path"):
        target = (cwd / path).resolve()
        root = worktree(target.parent)
        locked = {str((root / name).resolve()).lower() for name in load(root)} if root else set()
        if str(target).lower() in locked:
            return f"{target.name} is a locked test"
    elif event.get("hook_event_name") != "PostToolUse":
        if re.search(r"test_lock\.py\W+(?:un)?lock\b|test-locks", tool_input.get("command") or ""):
            return "only the main chat locks or unlocks tests"
    else:
        # the command may have worked in another worktree than the chat's folder: check every locked one it names
        command = (tool_input.get("command") or "").replace("\\", "/")
        roots = {root for root in (worktree(cwd), *map(Path, named_roots(command))) if root}
        if files := [f"{root.name}/{name}" for root in roots for name in newly_changed(root)]:
            return f"this command changed locked tests: {', '.join(files[:5])}. Put them back exactly as they were"
    return None


def named_roots(command: str) -> list[str]:
    found = re.findall(r"(?<![\w.])(?:[a-zA-Z]:)?/[\w./-]+", command)
    roots = (worktree(Path(re.sub(r"^/([a-zA-Z])/", r"\1:/", path) if sys.platform == "win32" else path)) for path in found)
    return [str(root) for root in roots if root]


def files_under(root: Path, names: list[str]) -> list[Path]:
    out: list[Path] = []
    for name in names:
        path = (root / name).resolve()
        if not path.exists():
            raise SystemExit(f"no such file: {name}")
        out += [p for p in path.rglob("*") if p.is_file() and "__pycache__" not in p.parts] if path.is_dir() else [path]
    return out


def command_line(args: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = worktree(Path.cwd().resolve())
    if root is None:
        raise SystemExit("not inside a git folder")
    if args[0] == "lock" and args[1:]:
        if lock_file(root).is_file():
            raise SystemExit("already locked: run check, then unlock, before a new lock")
        prints = {p.relative_to(root).as_posix(): fingerprint(p) for p in files_under(root, args[1:])}
        LOCKS.mkdir(parents=True, exist_ok=True)
        lock_file(root).write_text(json.dumps(prints, indent=1), encoding="utf-8")
        logging.info("locked %d files in %s", len(prints), root)
    elif args[0] == "check":
        if not lock_file(root).is_file():
            logging.info("NO LOCK here: nothing was compared")
            return 1
        bad = changed(root) + changed_in_git(root)
        logging.info("CHANGED: %s" if bad else "%d locked files unchanged", ", ".join(bad) if bad else len(load(root)))
        return int(bool(bad))
    elif args[0] == "unlock":
        lock_file(root).unlink(missing_ok=True)
        lock_file(root).with_suffix(".reported").unlink(missing_ok=True)
    else:
        raise SystemExit(__doc__)
    return 0


def main() -> int:
    if len(sys.argv) > 1:
        return command_line(sys.argv[1:])
    try:
        why = hook_reason(json.load(sys.stdin))
    except (ValueError, OSError, AttributeError):  # a broken lock must not stop a helper; `check` still runs at the end
        return 0
    if why:
        sys.stderr.write(f"BLOCKED by .claude/kit/test_lock.py: {why}. If the test is wrong, stop and report it.\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
