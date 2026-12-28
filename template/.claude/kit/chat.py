"""Carries the work from one chat to the next.

    start    a new chat gets facts (branch, open pull requests, last test run) and the plan from PLAN.md, so the owner only has to say "continue"
    stop     tells you once when it is time for a new chat; asks the AI once to update PLAN.md when a part is finished
    pre      notes the state just before a long chat is shortened

The hints go off with "chat_hints": false in .claude/kit.json. No error here ever stops a chat.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from guard import ROOT, config  # noqa: E402

PLAN_MAX = 6000  # characters
NEXT = "Type /clear for a fresh chat, then just say: continue"
FINISHED = re.compile(r"(?:^|[.!:]\s+|\*\*)(?!(?:nothing|no|none|not|if|when|once|until|after)\b)[^.!?\n]{0,80}\b(?:is|are) (?:now )?(?!not\b)(?:merged|live|finished)\b",
                      re.I | re.M)


def run(*command: str, seconds: int = 8) -> str:
    try:
        done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=seconds)
        return done.stdout.strip() if done.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def plan_page() -> str:
    try:
        return (ROOT / "PLAN.md").read_text(encoding="utf-8")
    except OSError:
        return ""


def parts(page: str) -> list[tuple[bool, str]]:
    """(done, text) of each "- [ ] ..." under "## Parts"."""
    found = re.search(r"^## Parts.*?\n(.*?)(?=^## |\Z)", re.sub(r"<!--.*?-->", "", page, flags=re.S), re.M | re.S)
    return [(m[1] in "xX", m[2].strip()) for m in re.finditer(r"^[-*] \[([ xX])\] (.*(?:\n(?![-*] \[|\n).*)*)", found[1] if found else "", re.M)]


def title(part: str) -> str:
    bold = re.search(r"\*\*(.+?)\*\*", part)
    return (bold[1] if bold else re.sub(r"^\d+\.\s*", "", part).split(".")[0]).strip(" .:,")[:60]


def memory(session: str) -> Path:
    return Path(tempfile.gettempdir()) / "workflow-kit" / (re.sub(r"\W", "", session)[:60] + ".json")


def recall(session: str) -> dict:
    try:
        return json.loads(memory(session).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def keep(session: str, **values: object) -> None:
    memory(session).parent.mkdir(exist_ok=True)
    memory(session).write_text(json.dumps({**recall(session), **values}), encoding="utf-8")


def facts() -> list[str]:
    changed = len(run("git", "status", "--porcelain").splitlines())
    out = [f"Branch {run('git', 'branch', '--show-current') or '(none)'}, {changed} files not committed. Last commit: {run('git', 'log', '-1', '--format=%h %s (%cr)') or 'none'}."]
    if pulls := run("gh", "pr", "list", "--limit", "20", "--json", "number,title,createdAt,author"):
        rows = [f"#{p['number']} {p['title'][:50]} ({p['author']['login']}, since {p['createdAt'][:10]})" for p in json.loads(pulls)]
        out.append("Open pull requests: " + ("; ".join(rows[:8]) or "none") + ".")
        if tests := json.loads(run("gh", "run", "list", "--limit", "1", "--status", "completed", "--json", "conclusion,headBranch,workflowName") or "[]"):
            out.append(f"Last GitHub run: {tests[0]['workflowName']} on {tests[0]['headBranch']}: {tests[0]['conclusion']}.")
    if not config().get("checks"):
        out.append('No test command is set in .claude/kit.json ("checks"). As soon as there is a test: python .claude/kit/check.py --first "<command>".')
    return out


def notes() -> list[str]:
    """The index of the project's memory: one line per page, so the AI knows what it can look up."""
    try:
        page = (ROOT / "docs/notes/index.md").read_text(encoding="utf-8")
    except OSError:
        return []
    return [line for line in page.splitlines() if line.startswith("- [[")]


def start(event: dict) -> str:
    session, page = event.get("session_id") or event.get("conversationId") or "", plan_page()
    plan = parts(page)
    done, todo = [p for d, p in plan if d], [p for d, p in plan if not d]
    shortened = event.get("source") == "compact"
    keep(session, since=time.time(), done=len(done), **({"shortened": True} if shortened else {}))
    text = ["Facts from the workflow kit (collected by a script just now):", *facts(), ""]
    if todo:
        text.append(f"There is a plan in PLAN.md: {len(done)} of {len(plan)} parts are done. The next part: {todo[0][:900]}")
        if len(todo) > 1:
            text.append("After that: " + "; ".join(title(p) for p in todo[1:6]))
        text.append('"continue", "go on" or the like means: go on with this plan (skill make-a-plan). Any other wish comes first.')
    else:
        text.append("No plan is open. When the owner wants something big, use the skill make-a-plan. Small wishes need no plan.")
    if known := notes():
        text += ["", f"The project's memory, docs/notes ({len(known)} pages). Open a page only when it fits:", "\n".join(known)[:1500]]
    if shortened:
        text += ["", "This chat was just shortened. Read PLAN.md again before going on.", recall(session).get("before", "")]
    return "\n".join(text)[:4000]


def tokens(transcript: str) -> int:
    """How much the last answer had to read: that is how full the chat is."""
    with open(transcript, "rb") as file:
        file.seek(0, 2)
        file.seek(max(0, file.tell() - 400_000))
        lines = file.read().decode("utf-8", "replace").splitlines()
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        usage = (entry.get("message") or {}).get("usage") if entry.get("type") == "assistant" and not entry.get("isSidechain") else None
        if usage:
            return sum(usage.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    return 0


def stop(event: dict) -> dict:
    session, page = event.get("session_id") or "", plan_page()
    mine, settings = recall(session), config()
    if event.get("background_tasks") or not page:
        return {}
    if not event.get("stop_hook_active") and not mine.get("asked"):
        if len(page) > PLAN_MAX:
            keep(session, asked=True)
            return {"decision": "block", "reason": f"PLAN.md has {len(page)} characters, the limit is {PLAN_MAX}. Shorten the parts that are done. Then finish your answer."}
        if parts(page) and mine.get("since") and (ROOT / "PLAN.md").stat().st_mtime < mine["since"] and FINISHED.search(event.get("last_assistant_message") or ""):
            keep(session, asked=True)
            return {"decision": "block", "reason": "Something was merged, went live or finished, but PLAN.md did not change in this chat. Tick off the part, or leave it when no part is done. Then finish your answer."}
    if settings.get("chat_hints", True) is False:
        return {}
    size, limit = tokens(event["transcript_path"]), int(settings.get("chat_full_tokens") or 150_000)
    plan = parts(page)
    done = sum(d for d, _ in plan)
    news = f"Part {done} of {len(plan)} is done and saved. {NEXT}" if done < len(plan) else "Every part of the plan is done. Type /clear before you start something new."
    hints = [("part", size > 60_000 and done > mine.get("done", done), news),
             ("full", size >= limit, f"This chat has become long, and long chats get slower and cost more. Finish this step, then: {NEXT}"),
             ("short", bool(mine.get("shortened")), f"This chat got too long and was shortened. Best go on in a new one. {NEXT}")]
    for name, true, text in hints:
        if true and not mine.get(f"hint_{name}"):
            keep(session, **{f"hint_{name}": True})
            return {"systemMessage": text}
    return {}


def main() -> None:
    mode, event = sys.argv[1], json.load(sys.stdin)
    if mode == "start" and "antigravity" in sys.argv:
        print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": start(event)}}]}))
    elif mode == "start":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": start(event)}}))
    elif mode == "stop":
        if found := stop(event):
            print(json.dumps(found))
    elif mode == "pre":
        keep(event.get("session_id") or "", before=f"Before: {run('git', 'log', '-1', '--oneline')} on {run('git', 'branch', '--show-current')}. Full chat, search it for exact details: {event.get('transcript_path')}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # a reminder must never stop a chat
        sys.stderr.write(f"workflow kit, chat.py skipped: {error!r}\n")
