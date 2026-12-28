"""When the AI says "done" although code changed after the last passing test, it is sent back once: test it, or say NOT VERIFIED.

Looks only at the present turn, never runs tests itself, and lets go on any error.
shortcut: it judges words and test output, so odd wording can slip through. It is a reminder, not a gate.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from guard import config  # noqa: E402
from shell import commands  # noqa: E402

EXT = (r"\.(?:py|pyi|js|jsx|ts|tsx|mjs|cjs|vue|svelte|astro|css|scss|less|html|go|rs|java|kt|kts|scala|cs|fs|vb|c|h|cc|cpp|hpp|m|mm|swift|dart|php|rb|ex|exs|erl|hs|lua|r|jl"
       r"|sql|sh|ps1|tf|proto|graphql|yaml|yml)\b")
CODE = re.compile(EXT, re.I)
SHELL_EDIT = re.compile(rf"\bsed\s+(?:-\S+\s+)*-i|(?:>|\btee\s)\s*[\"']?\S+{EXT}|\bgit\s+apply\b|\bpatch\s+-|write_(?:text|bytes)\(|open\([^)]*,\s*['\"][wa]", re.I)
CHECK = re.compile(
    r"^(pytest|vitest|jest|mocha|ava|cypress|playwright|tsc|vue-tsc|ctest|phpunit|pest|rspec|tox|nox|unittest|eslint|mypy|ruff|rubocop|phpstan|golangci-lint)\b"
    r"|^(npm|pnpm|yarn|bun|deno)\b.*\b(test|tests|build|check|lint|typecheck|e2e|vitest|jest|playwright|tsc)\b|^(npx|bunx) \S+|^(vite|next|astro|nuxt|ng|turbo|nx)\b.*\b(build|test)\b"
    r"|^go (test|build|vet)\b|^cargo (test|build|check|clippy|nextest)\b|^(mvn|mvnw|gradle|gradlew)\b.*\b(test|build|verify|check|package)\b|^dotnet (test|build)\b"
    r"|^(swift|flutter|dart|mix|rake|rails|zig|sbt|lein|stack|cabal) (test|build|analyze)\b|^xcodebuild\b|^(make|just|task)\b.*\b(test|tests|check|build|ci)\b|^node --test\b"
    r"|^python[\d.]* -m (pytest|unittest|mypy|tox)\b|^(python[\d.]*|py) \S*(manage\.py test|\.claude/kit/check\.py|test\w*\.py)\b|^(uv|poetry|pipenv|hatch|pdm) run\b.*\b(pytest|test|mypy)\b"
    r"|^artisan test\b|^php artisan test\b|^bundle exec (rspec|rake)\b|^docker[ -]compose\b.*\b(pytest|test)\b", re.I)
FAILED = re.compile(r"\b[1-9]\d* (?:failed|failing|failures?|errors?)\b|^(?:FAILED|FAIL|ERROR)\b|--- FAIL|Failed to compile|Build (?:failed|error)|BUILD FAILED"
                    r"|npm (?:ERR!|error)|^# fail [1-9]|test result: FAILED|error TS\d+|error\[E\d+\]|\bno tests? (?:ran|found|to run)\b|collected 0 items", re.I | re.M)
DONE = re.compile(r"\b(done|finished|fixed|works now|working now|all set|completed|implemented|ready to (?:merge|deploy|ship)|live now)\b", re.I)
NEGATION = re.compile(r"(?:not|never|no|nothing|none|until|before|once|when|if|unless|\w*n't)", re.I)
HONEST = re.compile(r"\bnot (?:yet )?(?:verified|tested|finished)\b|\bunverified\b|\buntested\b", re.I)
REASON = "Code changed after the last passing test, but the answer sounds finished. Run the test that fits the change, or say plainly NOT VERIFIED and what is left."


def from_owner(entry: dict) -> bool:
    """A message a person typed; tool results and texts put in by hooks also arrive as "user"."""
    if entry.get("type") != "user" or entry.get("isMeta"):
        return False
    if origin := entry.get("origin"):
        return origin.get("kind") == "human"
    content = (entry.get("message") or {}).get("content")
    return isinstance(content, str) or any(p.get("type") == "text" for p in content or [] if isinstance(p, dict))


def output(part: dict) -> str:
    content = part.get("content") or ""
    return content if isinstance(content, str) else "\n".join(p.get("text", "") for p in content if isinstance(p, dict))


def look(name: str, given: dict, own_checks: list[str]) -> tuple[bool, bool, bool]:
    """(edits code, runs a check, the check comes after the edit)"""
    if name in {"Edit", "Write", "MultiEdit"}:
        return bool(CODE.search(given.get("file_path") or "")), False, False
    if name not in {"Bash", "PowerShell"}:
        return False, False, False
    text = given.get("command") or ""
    edits = [m.start() for m in SHELL_EDIT.finditer(text)] if CODE.search(text) else []
    ran = [c.words[0] for c in commands(text, powershell=name == "PowerShell") if CHECK.search(c.text)]
    own = next((c for c in own_checks if c and c in text), None)
    last = max([text.rfind(w) for w in ran] + ([text.rfind(own)] if own else []), default=-1)
    return bool(edits), last >= 0, last > max(edits, default=-1)


def claims_done(reply: str) -> bool:
    if HONEST.search(reply):
        return False
    for sentence in re.split(r"(?<=[.!?:])\s+|\n+", reply):
        for claim in DONE.finditer(sentence):
            before = re.findall(r"[\w']+", sentence[:claim.start()][-80:])[-6:]
            if not any(NEGATION.fullmatch(word) for word in before):
                return True
    return False


def needs_check(entries: list[dict], own_checks: list[str]) -> bool:
    start = max((i for i, e in enumerate(entries) if from_owner(e)), default=0)
    calls: dict[str, tuple[bool, bool, bool]] = {}
    untested, reply = False, ""
    for entry in entries[start:]:
        content = (entry.get("message") or {}).get("content")
        for part in content if isinstance(content, list) else []:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "text" and entry.get("type") == "assistant":
                reply = part.get("text") or ""
            elif part.get("type") == "tool_use":
                calls[part.get("id")] = look(part.get("name") or "", part.get("input") or {}, own_checks)
            elif part.get("type") == "tool_result":
                edit, check, last = calls.get(part.get("tool_use_id"), (False, False, False))
                bad = bool(part.get("is_error"))
                if edit and (check or not bad):
                    untested = True
                if check and not bad and not FAILED.search(output(part)) and (last or not edit):
                    untested = False
    return untested and claims_done(reply)


def main() -> None:
    try:
        event = json.load(sys.stdin)
        if event.get("stop_hook_active"):
            return
        with open(event["transcript_path"], encoding="utf-8") as file:
            entries = [json.loads(line) for line in file if line.strip()]
        if event.get("last_assistant_message"):  # the file can be a moment behind
            entries.append({"type": "assistant", "message": {"content": [{"type": "text", "text": event["last_assistant_message"]}]}})
        if needs_check(entries, config().get("checks") or []):
            print(json.dumps({"decision": "block", "reason": REASON}))
    except Exception:  # a reminder must never lock a chat
        return


if __name__ == "__main__":
    main()
