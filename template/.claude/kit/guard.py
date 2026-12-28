"""Looks at every command and edit of the AI before it runs. Two answers besides "fine":

    deny   there is a better way, and the AI is told which one (push to main, merge past the checks)
    ask    you get a question, because it can destroy work or goes live. Only you can answer it.
           Codex and Gemini CLI cannot ask, so there the AI is refused and has to give you the command

Runs in Claude Code, Codex, Gemini CLI and Antigravity (`--in codex` and so on; without it: Claude Code).

What it does not see: what a script file does, and variables filled by another program. It is a seat belt, not a vault: for a
live database, also give the AI a login that can only read. Settings: .claude/kit.json. Test: python guard.py "git push -f"
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shell import SHELLS, Command, commands, local  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DENY, ASK = "deny", "ask"

READS = {"cat", "head", "tail", "less", "more", "grep", "egrep", "rg", "ls", "dir", "wc", "diff", "cmp", "stat", "file", "echo", "printf", "pwd", "date",
         "df", "du", "free", "uptime", "ps", "whoami", "hostname", "uname", "id", "which", "journalctl", "sort", "uniq", "cut", "jq", "tree", "test", "[",
         "true", "get-content", "get-childitem", "select-string", "write-output", "bat", "md5sum", "sha256sum"}
DB_CLIENTS = {"psql", "mysql", "mariadb", "sqlite3", "sqlcmd", "mongosh", "mongo", "clickhouse-client", "duckdb"}
READS_TWO = re.compile(r"^(docker (ps|logs|stats|inspect|images)|docker(-| )compose (ps|logs)|systemctl (status|is-active|list-units)"
                       r"|git (log|status|diff|show|rev-parse|branch|remote))\b")
DRY = re.compile(r"(^|\s)(--dry-run(=(?!none|false)\w+)?|--dryrun|--help|--version)(\s|$)")
WIPES = re.compile(
    r"\bprisma (migrate reset|db push\b.*--force-reset)|\b(rails|rake)\b.* ?db:(drop|reset|purge|schema:load)|\bmanage\.py (flush|reset_db)"
    r"|\bartisan (migrate:(fresh|reset|refresh)|db:wipe)|\bsupabase db reset|\bsequelize(-cli)?\b.* db:drop|\btypeorm\b.* schema:drop"
    r"|\bdrizzle-kit drop|\bknex\b.* migrate:rollback.*--all|\balembic\b.* downgrade base|\bmix ecto\.(drop|reset)|\bredis-cli\b.*\bflush(all|db)\b"
    r"|^dropdb\b|^mysqladmin\b.* drop\b|\bheroku pg:reset|\bdiesel database reset|\bsqlx database (drop|reset)", re.I)
SQL_WIPES = re.compile(r"\bdrop\s+(database|schema|table)\b|\btruncate\b|\bdelete\s+from\s+[\w.\"`]+\s*(;|$|\")|\bwhere\s+(true|1\s*=\s*1)\b|dropDatabase\(|\.drop\(\)"
                       r"|deleteMany\(\s*(\{\s*\})?\s*\)", re.I | re.M)
SQL_WRITES = re.compile(r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke|copy|vacuum|call|refresh|reindex|setval|nextval|into)\b|pg_(terminate|cancel|reload)|\\[!io]\b", re.I)
VOLUMES = re.compile(r"^docker volume (rm|remove|prune)\b|^docker system prune\b.*--volumes|^docker[ -]compose\b.* down\b.*(\s-\w*v\b|--volumes\b)", re.I)
LIVE = re.compile(
    r"^vercel\b.*(--prod\b|\s(promote|rollback|alias)\b)|^netlify\b.*deploy.*(--prod\b|\s-p\b)|^(fly|flyctl) (deploy|scale|destroy|apps destroy|secrets)\b"
    r"|^railway (up|down|redeploy)\b|^wrangler\b.*\b(deploy|publish|delete)\b|^firebase\b.*\b(deploy|firestore:delete)\b"
    r"|^kubectl\b.*\b(apply|delete|replace|patch|scale|rollout (restart|undo)|set|edit|drain|create)\b|^helm (install|upgrade|uninstall|rollback|delete)\b"
    r"|^(terraform|tofu|terragrunt)\b.*\b(apply|destroy|import|state rm)\b|^pulumi (up|destroy|update)\b|^cdk (deploy|destroy)\b"
    r"|^(sls|serverless) (deploy|remove)\b|^sam deploy\b|^eb (deploy|terminate)\b|^ansible-playbook\b|^cap \w+ deploy|^kamal (deploy|rollback|remove)\b"
    r"|^aws\b.*(\bs3 (rm|rb|sync|mv)\b|\s(delete|terminate|put|update|deploy)-)|^(gcloud|az)\b.*\b(deploy|delete|update)\b"
    r"|^heroku\b.*\b(apps:destroy|container:release|releases:rollback|config:set|ps:scale)\b"
    r"|^(npm|pnpm|yarn|bun)( npm| --?[\w-]+[ =]\S+)* (publish|unpublish)\b|^cargo publish\b|^twine upload\b|^(uv|poetry|flit|hatch) publish\b|^gem push\b"
    r"|^docker( image)? push\b|^docker( buildx)? build\b.*--push\b|^eas (submit|update)\b|^fastlane\b|^supabase (db push|functions deploy)\b|^prisma migrate deploy\b"
    r"|^gh (release (create|delete|edit)|repo (delete|edit|archive|rename)|workflow run|secret (set|delete))\b"
    r"|^(npm|pnpm|yarn|bun)( run)? [\w:.-]*(deploy|release|publish)(?=\s|:|$)|^(make|just|task) [\w:.-]*(deploy|release|publish)(?=\s|$)", re.I)
LIVE_SCRIPT = re.compile(r"(^|/)(?!test_|check[_-]|[\w.-]*(test|check|notes))[\w.-]*(deploy|release|publish)[\w.-]*\.(sh|py|js|mjs|ts|ps1|rb)$", re.I)
OWN = re.compile(r"(^|[/\\\s'\"=>])(\.claude[/\\](kit([/\\.]|$)|settings(\.local)?\.json)|\.codex[/\\](hooks\.json|config\.toml)|\.gemini[/\\]settings\.json"
                 r"|\.agents[/\\]hooks\.json)", re.I)


def config(root: Path = ROOT) -> dict:
    try:
        return json.loads((root / ".claude" / "kit.json").read_text(encoding="utf-8"))
    except OSError:
        return {}
    except ValueError:
        return {"broken": True}


def git(folder: str, *args: str) -> str:
    try:
        run = subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=4)
        return run.stdout.strip() if run.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def main_branches(folder: str) -> set[str]:
    head = git(folder, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    return {"main", "master"} | ({head.split("/", 1)[1]} if "/" in head else set())


def judge_push(args: list[str], folder: str, branch: str | None, settings: dict) -> tuple[str, str] | None:
    if {"--dry-run", "-n"} & set(args):
        return None
    flags = [a for a in args if a.startswith("-")]
    plain = [a for a in args if not a.startswith("-")]
    remote, refs = (plain[0] if plain else "origin"), plain[1:]
    current = branch or git(folder, "branch", "--show-current")
    targets = [r.lstrip("+").rsplit(":", 1)[-1].replace("refs/heads/", "", 1) for r in refs]
    targets = [current if t in {"HEAD", "@"} else t for t in targets]
    if not refs and "--tags" not in flags:
        targets = [current]
    protected = main_branches(folder) if settings.get("protect_main", True) else set()
    hit = protected & set(targets)
    on_main = bool(hit) or bool({"--all", "--branches", "--mirror"} & set(flags))
    force = any(f.startswith(("--force", "--mirror")) or re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", f) for f in flags) or any(r.startswith("+") for r in refs)
    removes = bool({"--delete", "-d"} & set(flags)) or any(r.startswith(":") for r in refs)
    if on_main and (force or removes):
        return DENY, "this rewrites or deletes the main branch. Push a branch and open a pull request"
    if hit and not any(git(folder, "rev-parse", "--verify", "-q", f"refs/remotes/{remote}/{b}") for b in protected):
        return ASK, "first push of the main branch"
    if on_main:
        return DENY, "no direct push to the main branch. Push a branch and open a pull request"
    if force or removes:
        return ASK, "this rewrites or deletes a branch on the server"
    if re.search(r"heroku|dokku|prod|live", remote, re.I):
        return ASK, f"pushing to '{remote}' goes live"
    return None


def judge_git(cmd: Command, settings: dict) -> tuple[str, str] | None:
    args, folder = list(cmd.args), cmd.folder
    while args and args[0].startswith("-"):  # options before the subcommand
        if args[0] == "-C" and len(args) > 1:
            folder = os.path.join(folder, local(args[1]))
        args = args[2:] if args[0] in {"-C", "-c", "--git-dir", "--work-tree"} else args[1:]
    if not args:
        return None
    sub, args = args[0], args[1:]
    if sub == "push":
        return judge_push(args, folder, cmd.branch, settings)
    if sub == "reset" and "--hard" in args and git(folder, "status", "--porcelain"):
        return ASK, "throws away changes that are not committed"
    if sub in {"checkout", "switch"} and {"-f", "--force", "--discard-changes"} & set(args) and git(folder, "status", "--porcelain"):
        return ASK, "throws away changes that are not committed"
    if sub == "clean" and any(re.fullmatch(r"-\w*f\w*|--force", a) for a in args) and not any(re.fullmatch(r"-\w*n\w*|--dry-run", a) for a in args):
        return ASK, "deletes files git does not know, they cannot be brought back"
    if sub in {"checkout", "restore"} and "--staged" not in args and {".", "./", "*", ":/"} & set(args) and git(folder, "status", "--porcelain"):
        return ASK, "throws away changes that are not committed"
    paths = args[args.index("--") + 1:] if "--" in args else args if sub == "restore" else []
    if sub in {"checkout", "restore"} and "--staged" not in args and paths and git(folder, "status", "--porcelain", "-uno", "--", *[p for p in paths if not p.startswith("-")]):
        return ASK, "throws away changes that are not committed"
    if sub == "stash" and args[:1] in (["drop"], ["clear"]):
        return ASK, "deletes stashed work"
    if sub == "branch" and {"-D", "--delete", "-d"} & set(args) and main_branches(folder) & set(args):
        return ASK, "deletes the main branch on this computer"
    if sub in {"filter-branch", "filter-repo"}:
        return ASK, "rewrites the whole history"
    return None


def judge_delete(cmd: Command) -> tuple[str, str] | None:
    if cmd.program == "find":
        first = next((i for i, a in enumerate(cmd.args) if a.startswith(("-", "(", "!"))), len(cmd.args))
        narrow = {"-name", "-iname", "-path", "-mtime", "-mmin", "-regex", "-size", "-empty", "-newer"} & set(cmd.args) and "*" not in cmd.args
        if narrow and not any(re.match(r"[/~$]|[a-zA-Z]:|\.\.", a) for a in cmd.args[:first]):
            return None
        cmd = Command(["rm", "-r", *(cmd.args[:first] or ["."])], cmd.folder)
    if not any(re.fullmatch(r"-[a-zA-Z]*r[a-zA-Z]*|--recursive|/s", a, re.I) and a.lower() != "-force" for a in cmd.args):
        return None
    here = Path(cmd.folder).resolve()
    for name in (a for a in cmd.args if not re.match(r"-|/[sq]$", a, re.I)):
        if re.fullmatch(r"/\*?|~/?\*?|\$\{?HOME\}?/?\*?|[a-zA-Z]:[/\\]?\*?|/[a-zA-Z]/?\*?", name):
            return DENY, f"deletes everything in {name}"
        if re.match(r"\$\{?\w+\}?/\*?$", name):
            return ASK, f"deletes the folder in {name}. If that is empty, it deletes much more"
        if name.startswith("$") and not re.match(r"\$(HOME\b|\{HOME\})", name):
            continue
        try:
            target = (here / local(name.rstrip("*") or ".")).resolve()
        except (OSError, ValueError):
            continue
        if target in [ROOT, *ROOT.parents, Path.home(), here, *here.parents]:
            return ASK, f"deletes the whole folder {target}"
        if target.name == ".git":
            return ASK, "deletes the git history"
        if target.name == ".claude":
            return ASK, "deletes the guard itself"
        temp = Path(tempfile.gettempdir()).resolve()
        if name.startswith("/tmp/") or temp in target.parents:
            continue
        top = Path(git(cmd.folder, "rev-parse", "--show-toplevel") or here)
        if top not in target.parents and ROOT not in target.parents:
            return ASK, f"deletes a folder outside this project: {target}"
    return None


def server_reads(text: str) -> bool:
    """True when everything that runs on the server only looks."""
    if re.search(r"(?<![0-9&])>{1,2}(?!\s*/dev/null|&)", text):
        return False
    return all(c.program in READS or READS_TWO.match(c.text) or (c.program == "find" and not {"-delete", "-exec", "-execdir"} & set(c.args))
               or database_reads(c.words) for c in commands(text))


def database_reads(words: list[str]) -> bool:
    """`psql -c "select ..."`, also inside `docker exec`."""
    start = next((i for i, w in enumerate(words) if w in DB_CLIENTS), None)
    if start is None or (start and words[0] not in {"docker", "docker-compose", "podman", "kubectl"}):
        return False
    asked = [words[i + 1] for i, w in enumerate(words[:-1]) if i > start and re.fullmatch(r"-\w*[ce]|--(command|execute|eval)", w)]
    return bool(asked) and all(re.match(r"\s*(select|with|show|explain|\\d)", a, re.I) and not SQL_WRITES.search(a) for a in asked)


def judge_server(cmd: Command, settings: dict) -> tuple[str, str] | None:
    hosts = settings.get("prod_hosts") or []
    if hosts and not any(h in cmd.text for h in hosts):
        return None
    if cmd.program == "ssh":
        words, skip = [], False
        for word in cmd.args:
            if skip:
                skip = False
            elif not words and word.startswith("-"):
                skip = word in {"-i", "-o", "-p", "-l", "-F", "-J", "-L", "-R", "-D", "-W", "-b", "-c", "-E", "-m", "-S"}
            else:
                words.append(word)
        remote = "\n".join(filter(None, [" ".join(words[1:]), cmd.stdin]))
        if not words or (remote and server_reads(remote)):
            return None
        return ASK, f"changes something on the server {words[0]}" if remote else f"opens the server {words[0]}"
    plain = [a for a in cmd.args if not a.startswith("-")]
    dry = cmd.program == "rsync" and any(re.fullmatch(r"-[a-zA-Z]*n[a-zA-Z]*|--dry-run", a) for a in cmd.args)
    if plain and not dry and (cmd.program == "sftp" or re.match(r"[\w.@-]{2,}:", plain[-1])):
        return ASK, f"copies files to the server {plain[-1].split(':')[0]}"
    return None


def judge_sql_file(cmd: Command) -> tuple[str, str] | None:
    """`psql -f x.sql` and `mysql < x.sql`: look into the file."""
    names = [cmd.words[i + 1] for i, w in enumerate(cmd.words[:-1]) if w in {"-f", "--file", "<"}] + [w[1:] for w in cmd.words if re.match(r"<\w", w)]
    for name in names:
        try:
            text = Path(cmd.folder, local(name)).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ASK, f"runs the database file {name}, which cannot be read here"
        if SQL_WIPES.search(text):
            return ASK, f"empties or deletes a database table (in {name})"
    return None


def judge_own(cmd: Command) -> tuple[str, str] | None:
    """The AI must not switch its own guard off."""
    if any(w.startswith("--dangerously-skip-permissions") for w in cmd.args) and cmd.program not in READS | {"git", "gh"}:
        return DENY, "starts an AI without any safety question"
    if cmd.program in {"mv", "move-item"} and any(re.search(r"(^|[/\\])\.claude[/\\]?$", w) for w in cmd.args[:-1]):
        return ASK, "moves the guard away"
    hits = [i for i, w in enumerate(cmd.words) if OWN.search(f" {w}")]
    if not hits:
        return None
    if not any(re.match(r"\d?>", cmd.words[i]) or (i and re.fullmatch(r"\d?>{1,2}\|?", cmd.words[i - 1])) for i in hits):  # nothing is written into it
        if cmd.program in READS or (cmd.program == "find" and not {"-delete", "-exec"} & set(cmd.args)):
            return None
        if cmd.program == "git" and {"add", "diff", "log", "show", "status", "commit", "blame"} & set(cmd.args[:3]):
            return None
        if cmd.program in {"cp", "copy-item"} and hits != [len(cmd.words) - 1]:
            return None  # copied from there, not to there
        if cmd.program == "sed" and not any(a.startswith(("-i", "--in-place")) for a in cmd.args):
            return None
        first = next((w for w in cmd.args if not w.startswith("-")), "")
        if (cmd.program in SHELLS or re.match(r"python|py$", cmd.program)) and "-c" not in cmd.args and OWN.search(f" {first}"):
            return None  # runs one of the kit's own tools
    return ASK, "changes the safety settings themselves"


def judge(cmd: Command, settings: dict) -> tuple[str, str] | None:
    if why := judge_own(cmd):
        return why
    if cmd.program == "git":
        return judge_git(cmd, settings)
    if cmd.program in {"rm", "remove-item", "ri", "rmdir", "rd", "del"} or (cmd.program == "find" and {"-delete", "rm"} & set(cmd.args)):
        return judge_delete(cmd)
    if cmd.program in {"ssh", "scp", "rsync", "sftp"}:
        return judge_server(cmd, settings)
    text = re.sub(r"^(python[\d.]*|py|php|ruby|bundle exec|poetry run|uv run|node|pnpm exec|pnpm dlx|yarn dlx) ", "", cmd.text)
    if re.match(r"mkfs", cmd.program) or (cmd.program == "dd" and re.search(r"\bof=/dev/(?!null)", text)):
        return ASK, "overwrites a whole disk"
    if DB_CLIENTS & set(cmd.words) and cmd.program not in READS and (why := judge_sql_file(cmd)):
        return why
    if DB_CLIENTS & set(cmd.words) and cmd.program not in READS and SQL_WIPES.search(f"{text}\n{cmd.stdin}"):
        return ASK, "empties or deletes a database table"
    if cmd.program in READS or DRY.search(text):
        return None
    if cmd.program == "gh":
        cmd = Command(["gh", *re.sub(r"(^|\0)(-R|--repo)(=|\0)[^\0]+", "", "\0".join(cmd.args)).strip("\0").split("\0")], cmd.folder)
        if cmd.args[:2] == ["pr", "merge"] or (cmd.args[:1] == ["api"] and re.search(r"/pulls/\d+/merge\b", text)):
            return DENY, "merge with: python .claude/kit/merge.py <number>. It checks tests and review first"
        if cmd.args[:1] == ["api"] and re.search(r"(-X|--method)[ =]?DELETE", text, re.I):
            return ASK, "deletes something on GitHub"
    if WIPES.search(text):
        return ASK, "empties or deletes a database"
    if VOLUMES.search(text):
        return ASK, "deletes Docker volumes, that is where local databases live"
    runs_file = cmd.program in SHELLS or re.match(r"python|py$|node$|ruby$", cmd.program)
    script = next((w for w in cmd.args if not w.startswith("-")), "") if runs_file else cmd.words[0]
    if cmd.program in SHELLS and "-n" in cmd.args:
        return None  # only checks the spelling of a script
    if LIVE.search(text) or LIVE_SCRIPT.search(script.replace("\\", "/")):
        return ASK, "this goes live or changes the live system"
    if cmd.program in {"curl", "wget", "http"} and any(site in text for site in settings.get("prod_sites") or []) \
            and re.search(r"(-X|--request)[ =]?(POST|PUT|PATCH|DELETE)|\s(-d|--data\S*|-F|--form|--post-data)\b", text):
        return ASK, "sends a change to the live site"
    return None


def verdict(text: str, folder: str = ".", powershell: bool = False, settings: dict | None = None) -> tuple[str, str] | None:
    settings = config() if settings is None else settings
    if settings.get("broken"):
        return ASK, ".claude/kit.json cannot be read, so your own settings do not count. Repair it"
    own = settings.get("guard") or {}
    if any(re.search(p, text) for p in own.get("deny") or []):
        return DENY, "your own rule in .claude/kit.json"
    parts = commands(text, folder, powershell)
    found = [v for c in parts if (v := judge(c, settings))]
    clients = "|".join(DB_CLIENTS)
    if any(DB_CLIENTS & set(c.words) and c.program not in READS for c in parts) and re.search(rf"\|\s*([^|;&\n]*\s)?({clients})\b", text) \
            and (SQL_WIPES.search(text) or re.search(rf"\b(cat|gunzip|zcat|type|get-content)\b[^;&\n]*\|\s*([^|;&\n]*\s)?({clients})\b", text, re.I)):
        found.append((ASK, "sends text into a database that can empty or delete it"))
    if any(re.search(p, text) for p in own.get("ask") or []):
        found.append((ASK, "your own rule in .claude/kit.json"))
    if any(re.fullmatch(p, text.strip()) for p in own.get("allow") or []):
        return None
    return next((v for v in found if v[0] == DENY), found[0] if found else None)


def answer(event: dict, ai: str = "claude") -> tuple[str, str] | None:
    call = event.get("toolCall") or {}  # Antigravity
    name, given = event.get("tool_name") or call.get("name") or "", event.get("tool_input") or call.get("args") or {}
    text = given.get("command") or given.get("CommandLine") or ""
    paths = [given[k] for k in ("file_path", "notebook_path", "Path") if given.get(k)]
    if name == "apply_patch":  # Codex: the patch names its files
        paths, text = re.findall(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)$", text, re.M), ""
    if any(OWN.search(f"/{path}") for path in paths):
        return ASK, "changes the safety settings themselves"
    folder = os.path.join(event.get("cwd") or ".", given.get("dir_path") or "")
    return verdict(text, folder, name == "PowerShell" or (ai != "claude" and os.name == "nt")) if text else None


def reply(found: tuple[str, str] | None, ai: str) -> str:
    if not found:
        return "{}" if ai == "antigravity" else ""
    decision, why = found[0], f"Workflow kit: {found[1]}."
    if decision == ASK and ai in {"codex", "gemini"}:
        decision, why = DENY, why + " Only the owner may do this. Do not look for a way around it: show them the exact command and why it is needed, so that they can run it."
    if ai == "gemini":
        return json.dumps({"decision": decision, "reason": why})
    if ai == "antigravity":
        return json.dumps({"decision": "force_ask" if decision == ASK else decision, "reason": why})
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": why}})


def main() -> int:
    ai = sys.argv[2] if sys.argv[1:2] == ["--in"] else "claude"
    if len(sys.argv) > 1 and ai == "claude":
        print(": ".join(verdict(" ".join(sys.argv[1:])) or ("fine",)))
        return 0
    try:
        found = answer(json.load(sys.stdin), ai)
    except Exception as error:  # a guard that breaks must say so, not wave things through
        found = ASK, f"the guard could not read this ({type(error).__name__})"
    if text := reply(found, ai):
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
