#!/usr/bin/env python3
"""AI workflow kit.

    python install.py ../my-app                     put the kit into a project, or update it (new or existing)
    python install.py skills ../my-app              choose optional skills from a list
    python install.py skills ../my-app grill-me design    the same without questions: names or whole groups
    python install.py list [group]                  show the optional skills
    python install.py uninstall ../my-app           take everything out again

--ai claude,codex,gemini,antigravity   which AIs the guard is connected to. Without it: Claude Code, and those found on this computer
--yes answers every question with yes. On Mac and Linux the command is usually python3.
Your own files are never overwritten. Before an existing settings file changes, you see the change.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "template"
RECORD = ".claude/kit/installed.json"
MARK = ".claude/kit/run.sh"  # every hook of ours has this in its command
OWNED = ".claude/kit/"  # ours: replaced by an update. Everything else belongs to the project after the first install
START, END = "<!-- workflow-kit:start -->", "<!-- workflow-kit:end -->"
BLOCKS = {
    "CLAUDE.md": "@.claude/kit/RULES.md",
    "AGENTS.md": "Read `.claude/kit/RULES.md` before anything else: the same rules count for every AI here. Skills are in `.claude/skills/`.\n"
                 "The guard may not run in your program, so ask the owner yourself before you deploy, delete data or change `.claude/`.",
    "GEMINI.md": "@./.claude/kit/RULES.md",
}
FIRST_LINES = {"CLAUDE.md": "# {name}\n\nTODO: what this project is, in one or two sentences, and what it is built with.\n\n", "AGENTS.md": "", "GEMINI.md": ""}
DENY_READS = ["Read(**/.env)", "Read(**/.env.local)", "Read(**/.env.production)"]
PROGRAMS = {"claude": "claude", "codex": "codex", "gemini": "gemini", "antigravity": "agy"}
FILES = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json", "gemini": ".gemini/settings.json", "antigravity": ".agents/hooks.json"}
YES = False


class Stop(Exception):
    pass


def ask(question: str) -> bool:
    if YES:
        return True
    if not sys.stdin.isatty():
        raise Stop(f"{question} Nobody can answer here. Add --yes to agree.")
    return input(f"{question} [y/N] ").strip().lower() in {"y", "yes"}


def digest(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def read(path: Path) -> str:
    return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n") if path.exists() else ""


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and b"\r\n" in path.read_bytes():  # keep the line endings of the file
        text = text.replace("\n", "\r\n")
    path.write_bytes(text.encode("utf-8"))


def inside(root: Path, name: str) -> Path:
    """A path from a record or a download must stay in the project."""
    path = root / name
    if root.resolve() not in path.resolve().parents:
        raise Stop(f"{name} points outside the project")
    return path


def record(root: Path) -> dict:
    empty = {"files": {}, "skills": {}, "deny": [], "settings": {}, "created": [], "ais": []}
    return {**empty, **json.loads(read(root / RECORD) or "{}")}


# --- settings.json ---

def prefix(root: Path) -> str:
    """Where the project is inside its git repository: "" or "packages/app/"."""
    run = subprocess.run(["git", "rev-parse", "--show-prefix"], cwd=root, capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
    return run.stdout.strip()


def our_hooks(ai: str, place: str = "") -> dict:
    """The hooks in the form each program wants. `place`: see prefix()."""
    def hook(script: str, seconds: int) -> dict:
        if ai == "claude":
            return {"type": "command", "command": f'sh "$CLAUDE_PROJECT_DIR/{MARK}" {script}', "timeout": seconds}
        # Started through git: it brings its own sh on Windows and goes to the top folder of the project first.
        return {"type": "command", "command": f"git -c \"alias.kit=!sh '{place}{MARK}' {script}\" kit", "timeout": seconds * (1000 if ai == "gemini" else 1)}

    guard, start = hook("guard.py" if ai == "claude" else f"guard.py --in {ai}", 15), hook(f"chat.py start{' antigravity' if ai == 'antigravity' else ''}", 40)
    if ai == "codex":
        return {"PreToolUse": [{"matcher": "^(Bash|apply_patch)$", "hooks": [guard]}], "SessionStart": [{"matcher": "startup|clear|compact", "hooks": [start]}]}
    if ai == "gemini":
        return {"BeforeTool": [{"matcher": "run_shell_command|write_file|replace", "hooks": [guard]}], "SessionStart": [{"hooks": [start]}]}
    if ai == "antigravity":
        return {"PreToolUse": [{"matcher": "run_command|write_file|edit_file", "hooks": [guard]}], "SessionStart": [start]}
    shell, edits = "Bash|PowerShell|Monitor", "Edit|Write|NotebookEdit"
    return {
        "PreToolUse": [{"matcher": f"{shell}|{edits}", "hooks": [guard, hook("test_lock.py", 10)]}],
        "PostToolUse": [{"matcher": shell, "hooks": [hook("test_lock.py", 10)]}],
        "Stop": [{"hooks": [hook("done_check.py", 15), hook("chat.py stop", 10)]}],
        "PreCompact": [{"hooks": [hook("chat.py pre", 20)]}],
        "SessionStart": [{"matcher": "startup|clear|compact", "hooks": [start]}],
    }


def without_ours(settings: dict, deny: list[str]) -> dict:
    out = json.loads(json.dumps(settings))
    out.pop("workflow-kit", None)  # Antigravity: one named entry
    for event, groups in list((out.get("hooks") or {}).items()):
        kept = []
        for group in groups:
            hooks = [h for h in group.get("hooks") or [] if MARK not in str(h.get("command", ""))]
            if hooks or not group.get("hooks"):
                kept.append({**group, "hooks": hooks} if "hooks" in group else group)
        if kept:
            out["hooks"][event] = kept
        else:
            del out["hooks"][event]
    if "hooks" in out and not out["hooks"]:
        del out["hooks"]
    rules = out.get("permissions") or {}
    if deny and "deny" in rules:
        rules["deny"] = [r for r in rules["deny"] if r not in deny]
        if not rules["deny"]:
            del rules["deny"]
        if not rules:
            del out["permissions"]
    return out


def merged(settings: dict, deny: list[str], ai: str, place: str = "") -> tuple[dict, list[str]]:
    """The project's settings plus ours, and which read rules are new."""
    out = without_ours(settings, deny)
    if ai == "antigravity":
        return {**out, "workflow-kit": our_hooks(ai, place)}, []
    for event, groups in our_hooks(ai, place).items():
        out.setdefault("hooks", {}).setdefault(event, []).extend(groups)
    if ai != "claude":
        return out, []
    rules = out.setdefault("permissions", {}).setdefault("deny", [])
    new = [r for r in DENY_READS if r not in rules]
    rules += new
    return out, new


def load_settings(path: Path) -> dict:
    try:
        settings = json.loads(read(path) or "{}")
        for groups in (settings.get("hooks") or {}).values():
            assert all(isinstance(g, dict) for g in groups)
    except (ValueError, AttributeError, AssertionError, TypeError):
        raise Stop(f"{path} is not valid JSON, so the guard cannot be switched on. Repair it and run this again. Nothing was changed.") from None
    if settings.get("disableAllHooks"):
        raise Stop(f'{path} says "disableAllHooks": true, so the guard would never run. Remove that line and run this again. Nothing was changed.')
    return settings


def dump(settings: dict) -> str:
    return json.dumps(settings, indent=2, ensure_ascii=False) + "\n"


# --- project ---

def with_block(old: str, name: str, project: str) -> str:
    block = f"{START}\n{BLOCKS[name]}\n{END}"
    if START in old and END in old:
        return re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, old, count=1, flags=re.S)
    if not old.strip():
        return FIRST_LINES[name].format(name=project) + block + "\n"
    return old.rstrip("\n") + f"\n\n{block}\n"


def guess_checks(root: Path) -> list[str]:
    found = []
    try:
        test = (json.loads(read(root / "package.json") or "{}").get("scripts") or {}).get("test") or ""
    except (ValueError, AttributeError):
        test = ""
    if test and "no test specified" not in test:
        found.append("npm test")
    if (root / "pytest.ini").exists() or "pytest" in read(root / "pyproject.toml") + read(root / "requirements.txt"):
        found.append("python -m pytest -q" if os.name == "nt" else "python3 -m pytest -q")
    return found + [c for f, c in (("go.mod", "go test ./..."), ("Cargo.toml", "cargo test")) if (root / f).exists()]


def shell() -> str | None:
    if found := shutil.which("sh"):
        return found
    git = shutil.which("git")  # Git for Windows brings sh, but not always on the PATH
    near = [p / "bin" / "sh.exe" for p in Path(git).resolve().parents] if git else []
    return next((str(p) for p in near if p.exists()), None)


def guard_works(root: Path, ai: str = "claude") -> str:
    """Starts the guard the way the program does. Empty when it really refuses a bad command, else the reason."""
    sh = shell()
    if not sh and ai == "claude":
        return "no 'sh' on this computer (Windows: install Git for Windows)"
    event = {"tool_name": "Bash", "cwd": str(root), "tool_input": {"command": "git push --force origin main"}}
    if ai == "antigravity":
        event = {"cwd": str(root), "toolCall": {"name": "run_command", "args": {"CommandLine": event["tool_input"]["command"]}}}
    command = [sh, (root / MARK).as_posix(), "guard.py"] if ai == "claude" else next(iter(our_hooks(ai, prefix(root)).values()))[0]["hooks"][0]["command"]
    run = subprocess.run(command, shell=ai != "claude", cwd=root, input=json.dumps(event), capture_output=True, text=True, encoding="utf-8", timeout=60)
    return "" if '"deny"' in run.stdout else (run.stderr.strip() or run.stdout.strip() or "it did not answer")[:300]


def install(root: Path, wanted: list[str]) -> int:
    if not shutil.which("git"):
        raise Stop("Git is missing: https://git-scm.com")
    if root.exists() and not root.is_dir():
        raise Stop(f"{root} is a file")
    known = record(root)
    found = [ai for ai, program in PROGRAMS.items() if ai == "claude" or shutil.which(program) or (root / FILES[ai]).exists()]
    ais = [ai for ai in FILES if ai in (wanted or known["ais"] or found)]
    load_settings(root / ".claude/settings.local.json")
    new, deny = {}, known["deny"]
    place = prefix(root) if root.exists() else ""
    old = {ai: load_settings(root / FILES[ai]) for ai in ais}  # all of them first: a broken file stops everything
    for ai in ais:
        new[ai], added = merged(old[ai], known["deny"], ai, place)
        deny = added if ai == "claude" else deny
        if read(root / FILES[ai]) and old[ai] != new[ai]:
            print(f"{root / FILES[ai]} gets these lines (yours stay):\n")
            print("\n".join(difflib.unified_diff(dump(old[ai]).splitlines(), dump(new[ai]).splitlines(), "now", "after", lineterm="", n=1)) + "\n")
            if not ask("Change it like this?"):
                raise Stop("Nothing was changed.")
    if not root.exists():
        root.mkdir(parents=True)
        if place := prefix(root):  # a new folder inside another repository
            new = {ai: merged(old[ai], known["deny"], ai, place)[0] for ai in ais}
    if subprocess.run(["git", "rev-parse", "--git-dir"], cwd=root, capture_output=True, stdin=subprocess.DEVNULL).returncode:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True, stdin=subprocess.DEVNULL)
        subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/main"], cwd=root, check=True, capture_output=True, stdin=subprocess.DEVNULL)
        print("Started a git repository here.")
    kept = []
    for source in sorted(p for p in TEMPLATE.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        name = source.relative_to(TEMPLATE).as_posix()
        data, target = source.read_bytes().replace(b"\r\n", b"\n"), inside(root, name)
        ours, before = name.startswith(OWNED), known["files"].get(name)
        if name == ".claude/kit.json" and (checks := guess_checks(root)):
            data = data.replace(b'"checks": []', b'"checks": ' + json.dumps(checks).encode())
        if target.exists():
            now = digest(target.read_bytes())
            if now == digest(data):
                known["files"][name] = now
                continue
            if not ours and now != before:
                kept.append(name)
                continue
            if ours and now != before:
                shutil.copy2(target, f"{target}.yours")
                kept.append(f"{name} (it is now {target.name}.yours, the kit's new version is active)")
        elif before and not ours:
            continue  # the owner deleted it on purpose
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        known["files"][name] = digest(data)
    done: set[Path] = set()
    for name in BLOCKS:
        file = root / name
        if (name == "GEMINI.md" and "gemini" not in ais) or file.resolve() in done:  # AGENTS.md is often a link to CLAUDE.md
            continue
        done.add(file.resolve())
        if not file.exists():
            known["created"].append(name)
        write(file, with_block(read(file), name, root.resolve().name))
    for ai in ais:
        file = root / FILES[ai]
        state = known["settings"].get(ai)
        before = state["before"] if state else read(file)
        if state and file.exists() and digest(file.read_bytes()) != state["after"]:
            before = ""  # changed by the owner since: an uninstall then takes out only our lines
        if read(file) != dump(new[ai]):
            write(file, dump(new[ai]))
        known["settings"][ai] = {"before": before, "after": digest(file.read_bytes())}
    known["deny"], known["ais"] = deny, [ai for ai in FILES if ai in known["settings"]]
    known["version"] = read(HERE / "VERSION").strip()
    write(root / RECORD, json.dumps(known, indent=1) + "\n")
    if kept:
        print("\nYour own version stays:\n" + "\n".join(f"  {k}" for k in kept))
    if subprocess.run(["git", "check-ignore", "-q", MARK], cwd=root).returncode == 0:
        print("\nNote: .gitignore leaves out .claude/, so other people and new copies of this project do not get the kit.")
    print()
    off = {ai: why for ai in known["ais"] if (why := guard_works(root, ai))}
    for ai in known["ais"]:
        state = f"PROTECTION IS OFF: {off[ai]}" if ai in off else "PROTECTION IS ON (tested: it refused a force push)"
        if ai == "codex" and ai not in off:
            state = "READY, BUT OFF UNTIL YOU SAY YES: open Codex here, trust the project, then type /hooks and trust the two hooks of the kit"
        print(f"{ai:12} {state}")
    if off:
        return 1
    print(f"\nKit {known['version']} is in {root.resolve()}\n\nNext: open your AI in that folder, agree to trust it, and tell it what you want to build, in your own words.\n"
          f"Optional skills: {Path(sys.executable).stem} install.py skills \"{root}\"")
    return 0


def remove_known(root: Path, files: dict[str, str]) -> list[str]:
    """Deletes files that are still exactly ours. Returns the changed ones, which stay."""
    changed = []
    for name, known in files.items():
        path = inside(root, name)
        if path.is_file():
            if digest(path.read_bytes()) == known:
                path.unlink()
            else:
                changed.append(name)
    for folder in sorted({p for n in files for p in (root / n).parents if root in p.parents}, key=lambda p: -len(p.parts)):
        if folder.name == "kit" and (folder / "__pycache__").is_dir():
            shutil.rmtree(folder / "__pycache__")
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    return changed


def uninstall(root: Path) -> int:
    if not (root / RECORD).exists():
        raise Stop(f"the kit is not installed in {root}")
    known = record(root)
    settings = {ai: load_settings(root / FILES[ai]) for ai in known["settings"]}
    if not ask(f"Take the workflow kit out of {root.resolve()}? Files you changed stay."):
        raise Stop("Nothing was changed.")
    for ai, state in known["settings"].items():
        file = root / FILES[ai]
        if not file.exists():
            continue
        if digest(file.read_bytes()) == state["after"] and state["before"]:
            write(file, state["before"])
        elif rest := without_ours(settings[ai], known["deny"] if ai == "claude" else []):
            write(file, dump(rest))
        else:
            file.unlink()
            if not any(file.parent.iterdir()):
                file.parent.rmdir()
    for name in BLOCKS:
        text = read(root / name)
        if START not in text:
            continue
        rest = re.sub(r"\n*" + re.escape(START) + r".*?" + re.escape(END) + r"\n?", "\n", text, flags=re.S).lstrip("\n")
        if name in known["created"] and rest.strip() == FIRST_LINES[name].format(name=root.resolve().name).strip():
            (root / name).unlink()
        else:
            write(root / name, rest)
    (root / RECORD).unlink()
    changed = remove_known(root, {**known["files"], **{f: d for skill in known["skills"].values() for f, d in skill.items()}})
    print("The kit is out." + ("\nThese stay, because you changed them:\n" + "\n".join(f"  {c}" for c in changed) if changed else ""))
    return 0


# --- optional skills ---

def catalog() -> dict:
    return json.loads(read(HERE / "catalog.json"))


def show(items: list[dict], sources: dict) -> None:
    for number, item in enumerate(items, 1):
        print(f"{number:3}. {item['name']} ({sources[item['source']]['author']})\n     {item['about']}")


def pick(items: list[dict], answer: str) -> list[dict]:
    """"1 3 5-7", or "all"."""
    if answer.strip().lower() == "all":
        return items
    wanted: set[int] = set()
    for part in re.split(r"[\s,]+", answer.strip()):
        if m := re.fullmatch(r"(\d{1,4})(?:-(\d{1,4}))?", part):
            wanted.update(range(int(m[1]), int(m[2] or m[1]) + 1))
    return [item for number, item in enumerate(items, 1) if number in wanted]


def choose(all_skills: list[dict], sources: dict) -> list[dict]:
    groups = list(dict.fromkeys(s["group"] for s in all_skills))
    print("Groups:\n" + "\n".join(f"{n:3}. {g} ({sum(s['group'] == g for s in all_skills)})" for n, g in enumerate(groups, 1)))
    chosen = []
    for number in re.findall(r"\d+", input("Which groups do you want to look at? Numbers, for example 1 3: ")):
        if not 1 <= int(number) <= len(groups):
            continue
        items = [s for s in all_skills if s["group"] == groups[int(number) - 1]]
        print(f"\n== {groups[int(number) - 1]}")
        show(items, sources)
        chosen += pick(items, input("Which ones? Numbers like 1 3 5-7, or all, or Enter for none: "))
    return chosen


def fetch(source: dict, items: list[dict], root: Path, known: dict) -> list[str]:
    """Copies skills from the author's repo at the fixed version, with licence and origin. Returns the problems."""
    problems = []
    folder = Path(tempfile.mkdtemp(prefix="workflow-kit-"))

    def git(*args: str) -> None:
        run = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.symlinks=false", "-c", "core.longpaths=true", *args], cwd=folder,
                             capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=300,
                             env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"})
        if run.returncode:
            raise Stop(f"{source['repo']}: {run.stderr.strip()[:200]}")

    try:
        base = os.environ.get("KIT_SOURCE_BASE", "https://github.com")  # the tests use a folder on this computer
        git("init", "-q")
        git("remote", "add", "origin", f"{base}/{source['repo']}")
        git("config", "remote.origin.promisor", "true")  # so that git fetches single files later
        git("config", "remote.origin.partialclonefilter", "blob:none")
        git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", source["commit"])
        paths = [i["path"] for i in items]
        if "." not in paths:  # get only these folders and the licence, not the whole repo
            git("sparse-checkout", "set", "--no-cone", *[f"/{p}/" for p in paths], *[f"/{f}" for f in [source["license_file"]] if f])
        git("checkout", "-q", "FETCH_HEAD")
        for item in items:
            origin, target = folder / item["path"], root / ".claude/skills" / item["name"]
            before = known["skills"].get(item["name"], {})
            if target.exists() and any(digest(p.read_bytes()) != before.get(p.relative_to(root).as_posix()) for p in target.rglob("*") if p.is_file()):
                problems.append(f"{item['name']}: a skill with this name is already there and is yours, so it stays")
                continue
            files = {f.relative_to(origin).as_posix(): f.read_bytes() for f in sorted(origin.rglob("*"))
                     if f.is_file() and not f.is_symlink() and ".git" not in f.relative_to(origin).parts}
            if source["license_file"] and not any(re.match(r"LICEN[SC]E", n, re.I) for n in files):
                files["LICENSE"] = (folder / source["license_file"]).read_bytes()
            files["SOURCE.txt"] = (f"From: https://github.com/{source['repo']}/tree/{source['commit']}/{item['path']}\n"
                                   f"Author: {source['author']}\nLicence: {source['license']}\n").encode()
            if target.exists():
                shutil.rmtree(target)
            saved = {}
            for name, data in files.items():
                path = inside(root, f".claude/skills/{item['name']}/{name}")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                saved[f".claude/skills/{item['name']}/{name}"] = digest(data)
            known["skills"][item["name"]] = saved
    finally:
        for path in folder.rglob("*"):  # git makes its files read-only, and Windows then refuses to delete them
            if path.is_file():
                path.chmod(0o600)
        shutil.rmtree(folder, ignore_errors=True)
    return problems


def skills(root: Path, wanted: list[str]) -> int:
    if not (root / RECORD).exists():
        raise Stop(f"install the kit first: python install.py {root}")
    data = catalog()
    names = {s["name"] for s in data["skills"]} | {s["group"] for s in data["skills"]}
    if unknown := [w for w in wanted if w not in names]:
        near = [f"{u} (did you mean: {', '.join(difflib.get_close_matches(u, names, 3)) or '?'})" for u in unknown]
        raise Stop("not in the list: " + "; ".join(near))
    if not wanted and not sys.stdin.isatty():
        raise Stop("name the skills or groups you want. See: python install.py list")
    chosen = [s for s in data["skills"] if s["name"] in wanted or s["group"] in wanted] if wanted else choose(data["skills"], data["sources"])
    chosen = list({s["name"]: s for s in chosen}.values())
    if not chosen:
        print("Nothing chosen.")
        return 0
    if len(chosen) > 25:
        print(f"\n{len(chosen)} skills: the AI reads a line about each one in every chat, so a long list costs more and it finds the right one less often.")
    print(f"\n{len(chosen)} skills come from their authors on GitHub, at a fixed version. We did not check them for safety: a skill is text the AI\n"
          "follows, and some bring scripts. Read a skill before you trust it.")
    if not ask("Get them?"):
        raise Stop("Nothing was changed.")
    known, problems = record(root), []
    for key in dict.fromkeys(s["source"] for s in chosen):
        try:
            problems += fetch(data["sources"][key], [s for s in chosen if s["source"] == key], root, known)
        except (Stop, OSError, subprocess.SubprocessError) as error:
            problems.append(str(error))
        write(root / RECORD, json.dumps(known, indent=1) + "\n")  # after each author: a later failure loses nothing
    there = [s["name"] for s in chosen if s["name"] in known["skills"]]
    print(f"\n{len(there)} of {len(chosen)} skills are in {root / '.claude/skills'}. Start a new chat to use them.")
    if problems:
        print("Not done:\n" + "\n".join(f"  {p}" for p in problems))
    return 1 if problems else 0


def main(args: list[str]) -> int:
    global YES
    YES = "--yes" in args or "-y" in args
    args = [a for a in args if a not in {"--yes", "-y"}]
    try:
        ais: list[str] = []
        if "--ai" in args:
            at = args.index("--ai")
            ais, args = [a for a in "".join(args[at + 1:at + 2]).lower().split(",") if a], args[:at] + args[at + 2:]
            if not ais or set(ais) - set(FILES):
                raise Stop(f"--ai needs one or more of: {', '.join(FILES)}, with commas and without spaces")
        if not args or args[0].startswith("-"):
            print(__doc__)
            return 0 if args[:1] in (["--help"], ["-h"]) else 2
        if args[0] == "list":
            data = catalog()
            for group in dict.fromkeys(s["group"] for s in data["skills"]):
                if len(args) == 1 or group in args[1:]:
                    print(f"\n== {group}")
                    show([s for s in data["skills"] if s["group"] == group], data["sources"])
            return 0
        if args[0] in {"skills", "uninstall"}:
            if len(args) < 2:
                raise Stop(f"which project? python install.py {args[0]} ../my-app")
            # not resolve(): on Windows, Python 3.9 leaves the path of a new folder as it is
            root = Path(os.path.abspath(os.path.expanduser(args[1])))
            return skills(root, args[2:]) if args[0] == "skills" else uninstall(root)
        if len(args) > 1:
            raise Stop("one project at a time. A path with spaces needs quotes")
        return install(Path(os.path.abspath(os.path.expanduser(args[0]))), ais)
    except Stop as why:
        print(f"\nSTOPPED: {why}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    if sys.version_info < (3, 9):
        sys.exit("Python 3.9 or newer is needed.")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
