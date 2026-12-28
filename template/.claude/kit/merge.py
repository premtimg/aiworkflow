"""Merges a pull request only when it is tested and, for risky code, read by someone else.

    python .claude/kit/merge.py 12          check, then merge
    python .claude/kit/merge.py 12 --dry    only check

1. The tests passed on exactly the newest commit: on GitHub, or with check.py when GitHub runs none.
2. Risky code (login, payments, data, deploy, this kit ...) was reviewed: an approval on GitHub by someone else, or a line in the
   pull request: "Reviewed by: Anna, commit 1a2b3c4". A person or a second AI chat, but not the one that wrote the code.
3. A removed or skipped test has a reason: "Weakened-tests reason: ...".

It believes the review line, as a team believes its members. To enforce it, protect the main branch on GitHub.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import result_file  # noqa: E402

RISKY = re.compile(r"auth|charge|users?[/.]|wipe|release|login|session|password|passwd|secret|token|credential|permission|crypt|payment|billing|invoice|checkout|stripe|paypal|price|refund|consent|privacy|gdpr"
                   r"|e?mail|webhook|delete|purge|admin|migrat|schema|\.sql$|\.prisma$|(^|/)\.env|docker|compose|deploy|terraform|\.tf$|k8s|helm|(^|/)\.github/|(^|/)\.claude/|\.gitlab-ci"
                   r"|install[^/]*\.(sh|ps1|py)$", re.I)
TEXT = re.compile(r"\.(md|mdx|txt|rst|png|jpe?g|svg|gif|webp|ico)$|(^|/)LICENSE", re.I)
TEST_FILE = re.compile(r"(^|/)(tests?|specs?|__tests__|e2e)/|(^|[/_.-])(test|tests|spec)[_.-]|[_.-](test|tests|spec)\.|Tests?\.(java|kt|cs|php|swift)$", re.I)
TEST_LINE = re.compile(r"\bassert|\bexpect\s*\(|\bshould\b|\brequire\.\w+\(|\bt\.(Error|Fatal)|\bXCTAssert|\bverify\(|^\s*(async )?def test_|^\s*(it|test|describe)\s*[.(]|^\s*func Test|#\[test\]|@Test\b")
SKIP_LINE = re.compile(r"importorskip|\bxfail\b|\bskip(If|Unless|Test)?\b|\.only\b|\bxit\(|\bxdescribe\(|@Ignore\b|@Disabled\b|#\[ignore\]|\.todo\(", re.I)


class Refused(Exception):
    pass


def run(*command: str) -> str:
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    if done.returncode:
        raise Refused(f"'{' '.join(command[:4])}' failed: {done.stderr.strip()[:300]}")
    return done.stdout


def files_of(diff: str) -> list[tuple[str, str, list[str], list[str]]]:
    """(old name, new name, removed lines, added lines) of each file."""
    out: list[tuple[str, str, list[str], list[str]]] = []
    inside = False
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            names = re.match(r'diff --git "?a/(.*?)"? "?b/(.*?)"?$', line)
            out.append((names[1] if names else line, names[2] if names else line, [], []))
            inside = False
        elif line.startswith("@@"):
            inside = True
        elif out and inside and line.startswith("-"):
            out[-1][2].append(line[1:])
        elif out and inside and line.startswith("+"):
            out[-1][3].append(line[1:])
    return out


def weakened(diff: str) -> list[str]:
    found = []
    for old, new, removed, added in files_of(diff):
        if not (TEST_FILE.search(old) or TEST_FILE.search(new)):
            continue
        kept = {line.strip() for line in added}  # a line that only moved or was indented is not lost
        if any(TEST_LINE.search(line) and line.strip() not in kept for line in removed) or any(SKIP_LINE.search(line) for line in added):
            found.append(new)
    return found


def risky(diff: str, own: list[str]) -> list[str]:
    names = sorted({name for old, new, *_ in files_of(diff) for name in (old, new)})
    return [n for n in names if any(re.search(p, n) for p in own) or (RISKY.search(n) and not TEXT.search(n) and not TEST_FILE.search(n))]


def lines_of(body: str, name: str) -> list[str]:
    """`Name: value` lines of the pull request, outside comments and code blocks."""
    body = re.sub(r"<!--.*?-->|^```.*?^```", "", body.replace("\r", ""), flags=re.S | re.M)
    return [v.strip() for v in re.findall(rf"^[ *_-]*{name}[*_]*:[*_]* *(\S.*)$", body, re.M | re.I)]


def tested(pull: dict, base_checks: list[str] | None, local: dict | None) -> str:
    """Where the tests passed on the newest commit. `base_checks`: the commands on the main branch, so a pull request cannot make its own easier."""
    results = [(c.get("name") or c.get("context") or "?", (c.get("conclusion") or c.get("state") or c.get("status") or "").upper()) for c in pull.get("statusCheckRollup") or []]
    if results:
        bad = {n: r for n, r in results if r not in {"SUCCESS", "NEUTRAL", "SKIPPED"}}
        if bad:
            raise Refused("GitHub: " + ", ".join(f"{n} is {r.lower() or 'not finished'}" for n, r in bad.items()))
        if any(r == "SUCCESS" for _, r in results):
            return "GitHub"
    if not local or not local.get("passed"):
        raise Refused(f"no passing tests for commit {pull['headRefOid'][:8]}. Check it out and run: python .claude/kit/check.py")
    if base_checks and local.get("checks") != base_checks:
        raise Refused("the test commands differ from those on the main branch. Merge a change of the commands on its own, with a review")
    return "check.py on this computer"


def reviewed(pull: dict, needed: list[str]) -> str:
    author, head = pull["author"]["login"], pull["headRefOid"]
    latest = {r["author"]["login"]: r["state"] for r in pull.get("reviews") or [] if r.get("state") in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}}
    if unhappy := [who for who, state in latest.items() if state == "CHANGES_REQUESTED"]:
        raise Refused(f"{', '.join(unhappy)} asked for changes")
    for review in reversed(pull.get("reviews") or []):
        if review.get("state") == "APPROVED" and review["author"]["login"] != author and (review.get("commit") or {}).get("oid", head) == head:
            return f"approved by {review['author']['login']}"
    said = lines_of(pull.get("body") or "", "Reviewed by")
    if not needed:
        return said[-1] if said else "not needed"
    why = f"needs a review, because of: {', '.join(needed[:5])}"
    if not said or re.match(r"none|nobody|no one|not |n/a|todo|pending|tbd|<|-", said[-1], re.I):
        raise Refused(why + f". Add a line to the pull request: 'Reviewed by: <who>, commit {head[:8]}'")
    seen = re.findall(r"\b[0-9a-f]{7,40}\b", said[-1])
    if not seen or not head.startswith(seen[-1]):
        raise Refused(f"the review does not name the newest commit {head[:8]}, so the last change was not read")
    return said[-1]


def main(args: list[str]) -> int:
    if not args or not args[0].isdigit() or set(args[1:]) - {"--dry"}:
        print(__doc__)
        return 2
    number = args[0]
    try:
        pull = json.loads(run("gh", "pr", "view", number, "--json", "state,isDraft,body,author,reviews,headRefOid,baseRefName,statusCheckRollup"))
        if pull["state"] != "OPEN" or pull["isDraft"]:
            raise Refused("the pull request is a draft or not open")
        head, base = pull["headRefOid"], pull["baseRefName"]
        run("git", "fetch", "-q", "origin", base, f"pull/{number}/head")
        base_commit = run("git", "ls-remote", "origin", f"refs/heads/{base}").split()[0]
        diff = run("git", "-c", "core.quotePath=false", "diff", "--no-ext-diff", "--no-color", "--no-renames", f"{base_commit}...{head}")
        try:
            settings = json.loads(run("git", "show", f"{base_commit}:.claude/kit.json"))
        except (Refused, ValueError):
            settings = {}  # the pull request that brings the kit in
        file = result_file(head)
        where = tested(pull, settings.get("checks"), json.loads(file.read_text(encoding="utf-8")) if file.exists() else None)
        weak = weakened(diff)
        if weak and not lines_of(pull.get("body") or "", "Weakened-tests reason"):
            raise Refused(f"a test was removed, changed or skipped in {', '.join(weak[:5])}. Add 'Weakened-tests reason: <why>' to the pull request")
        who = reviewed(pull, risky(diff, settings.get("critical_paths") or []) + weak)
        print(f"OK #{number}: tests passed on {head[:8]} ({where}); review: {who}")
        if "--dry" in args:
            return 0
        allowed = json.loads(run("gh", "repo", "view", "--json", "squashMergeAllowed,mergeCommitAllowed"))
        way = "--squash" if allowed["squashMergeAllowed"] else "--merge" if allowed["mergeCommitAllowed"] else "--rebase"
        run("gh", "pr", "merge", number, way, "--match-head-commit", head)
        if json.loads(run("gh", "pr", "view", number, "--json", "state"))["state"] != "MERGED":
            raise Refused("GitHub has not merged it yet (a merge queue or a rule of the repo)")
        print(f"merged #{number}. Merged is not live: say which of the two it is.")
        return 0
    except Refused as why:
        print(f"NOT MERGED #{number}: {why}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
