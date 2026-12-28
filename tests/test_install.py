import json
import os
import shutil
import subprocess
import sys

import install
import pytest
from conftest import REPO, git


@pytest.fixture
def app(tmp_path):
    """An existing project with its own settings, hook and texts."""
    folder = tmp_path / "my app"
    folder.mkdir()
    git(folder, "init", "-q")
    own = {"model": "opus", "permissions": {"deny": ["Read(**/.env)", "Bash(x:*)"]},
           "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "my-hook"}]}]}}
    (folder / ".claude").mkdir()
    (folder / ".claude/settings.json").write_text(json.dumps(own, indent=4))
    (folder / "CLAUDE.md").write_text("# Mine\n\nMy rule.\n")
    (folder / "PLAN.md").write_text("my page\n")
    (folder / "package.json").write_text('{"scripts": {"test": "vitest"}}')
    git(folder, "add", "-A")
    git(folder, "commit", "-qm", "mine")
    return folder


def run(*args):
    args = [str(a) for a in args]
    if args[0] not in {"skills", "uninstall"} and "--ai" not in args:
        args += ["--ai", "claude"]  # not what happens to be on this computer
    return install.main(args)


ALL = "claude,codex,gemini,antigravity"


def test_all_four_programs(app, capsys):
    (app / ".gemini").mkdir()
    (app / ".gemini/settings.json").write_bytes(b'{\r\n  "theme": "x"\r\n}\r\n')
    git(app, "add", "-A")
    git(app, "commit", "-qm", "gemini")
    assert run(app, "--yes", "--ai", ALL) == 0
    out = capsys.readouterr().out
    assert out.count("PROTECTION IS ON") == 3 and "OFF UNTIL YOU SAY YES" in out
    assert json.loads((app / ".gemini/settings.json").read_text())["theme"] == "x"
    assert "workflow-kit" in json.loads((app / ".agents/hooks.json").read_text())
    assert "RULES.md" in (app / "GEMINI.md").read_text()
    assert run(app) == 0  # an update keeps the others connected
    assert json.loads((app / install.RECORD).read_text())["ais"] == ALL.split(",")
    assert run("uninstall", app, "--yes") == 0
    assert git(app, "status", "--porcelain") == "" and not (app / ".codex").exists()


@pytest.mark.parametrize("there", [True, False])
def test_project_inside_a_bigger_repo(app, there, capsys):
    folder = app / "packages" / "the shop"
    if there:
        folder.mkdir(parents=True)
    assert run(folder, "--ai", ALL) == 0 and capsys.readouterr().out.count("PROTECTION IS ON") == 3
    assert not (folder / ".git").exists()
    assert run("uninstall", folder, "--yes") == 0 and git(app, "status", "--porcelain") == ""


def test_only_codex(tmp_path):
    folder = tmp_path / "x"
    assert run(folder, "--ai", "codex") == 0
    assert not (folder / ".claude/settings.json").exists() and (folder / ".codex/hooks.json").exists()
    assert run(folder, "--ai", "nonsense") == 1 and run(folder, "--ai") == 1


def test_new_project(tmp_path, capsys):
    folder = tmp_path / "new"
    assert run(folder) == 0
    assert "PROTECTION IS ON" in capsys.readouterr().out
    assert git(folder, "symbolic-ref", "--short", "HEAD") == "main"
    assert (folder / "CLAUDE.md").read_text().startswith("# new")
    assert run("uninstall", folder, "--yes") == 0
    assert [p.name for p in folder.iterdir()] == [".git"]


def test_existing_project_keeps_everything_and_comes_back_exactly(app, capsys):
    assert run(app, "--yes") == 0
    out = capsys.readouterr().out
    assert "yours stay" in out and "PLAN.md" in out
    settings = json.loads((app / ".claude/settings.json").read_text())
    assert settings["model"] == "opus" and settings["hooks"]["Stop"][0]["hooks"][0]["command"] == "my-hook"
    assert len(settings["hooks"]["Stop"]) == 2 and settings["permissions"]["deny"].count("Read(**/.env)") == 1
    assert "My rule." in (app / "CLAUDE.md").read_text() and (app / "PLAN.md").read_text() == "my page\n"
    assert json.loads((app / ".claude/kit.json").read_text())["checks"] == ["npm test"]
    assert run("uninstall", app, "--yes") == 0
    assert git(app, "status", "--porcelain") == ""


def test_plain_folder_name(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert run("new") == 0 and "PROTECTION IS ON" in capsys.readouterr().out
    assert run("uninstall", "new", "--yes") == 0


def test_twice_is_the_same_as_once(app):
    run(app, "--yes", "--ai", ALL)
    before = {p: p.read_bytes() for p in app.rglob("*") if p.is_file() and ".git" not in p.parts}
    assert run(app) == 0  # nothing left to ask
    assert before == {p: p.read_bytes() for p in app.rglob("*") if p.is_file() and ".git" not in p.parts}


def test_update_replaces_our_files_and_keeps_yours(app, tmp_path, monkeypatch):
    run(app, "--yes")
    (app / ".claude/kit.json").write_text('{"checks": ["mine"]}')
    (app / ".claude/agents/checker.md").write_text("mine")
    (app / ".claude/agents/builder.md").unlink()
    (app / ".claude/kit/chat.py").write_text("mine")
    newer = tmp_path / "newer"
    shutil.copytree(REPO / "template", newer)
    (newer / ".claude/kit/RULES.md").write_text("new rules")
    (newer / ".claude/agents/reviewer.md").write_text("new reviewer")
    monkeypatch.setattr(install, "TEMPLATE", newer)
    assert run(app) == 0
    assert (app / ".claude/kit/RULES.md").read_text() == "new rules"
    assert (app / ".claude/agents/reviewer.md").read_text() == "new reviewer"
    assert (app / ".claude/kit.json").read_text() == '{"checks": ["mine"]}' and (app / ".claude/agents/checker.md").read_text() == "mine"
    assert not (app / ".claude/agents/builder.md").exists()
    assert (app / ".claude/kit/chat.py.yours").read_text() == "mine"


def test_own_changes_survive_the_uninstall(app):
    run(app, "--yes")
    settings = json.loads((app / ".claude/settings.json").read_text())
    settings["theme"] = "dark"
    (app / ".claude/settings.json").write_text(json.dumps(settings))
    (app / "docs/notes/index.md").write_text("my notes")
    (app / "docs/notes/own.md").write_text("more")
    assert run("uninstall", app, "--yes") == 0
    left = json.loads((app / ".claude/settings.json").read_text())
    assert left["theme"] == "dark" and "PreToolUse" not in left["hooks"] and left["permissions"]["deny"] == ["Read(**/.env)", "Bash(x:*)"]
    assert (app / "docs/notes/index.md").read_text() == "my notes" and (app / "docs/notes/own.md").exists()


def test_change_update_uninstall_keeps_the_change(app):
    run(app, "--yes")
    file = app / ".claude/settings.json"
    file.write_text(json.dumps({**json.loads(file.read_text()), "env": {"A": "1"}}))
    assert run(app, "--yes") == 0 and run("uninstall", app, "--yes") == 0
    assert json.loads(file.read_text())["env"] == {"A": "1"}


@pytest.mark.parametrize("text", ["{ // comment\n}", "[1]", '{"disableAllHooks": true}', '{"hooks": {"Stop": ["x"]}}'])
def test_settings_that_cannot_work_stop_everything(app, text, capsys):
    (app / ".claude/settings.json").write_text(text)
    assert run(app, "--yes") == 1
    assert "Nothing was changed" in capsys.readouterr().err
    assert not (app / ".claude/kit").exists() and (app / ".claude/settings.json").read_text() == text


def test_without_a_yes_nothing_changes(app, monkeypatch):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False, raising=False)
    assert run(app) == 1 and git(app, "status", "--porcelain") == ""


def test_says_when_the_protection_is_off(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(install, "shell", lambda: None)
    assert run(tmp_path / "x") == 1
    assert "PROTECTION IS OFF" in capsys.readouterr().out


def test_every_hook_starts_the_way_claude_code_starts_it(tmp_path):
    folder = tmp_path / "with space"
    run(folder)
    event = {"session_id": "kit-test", "cwd": str(folder), "tool_name": "Bash", "tool_input": {"command": "ls"}, "transcript_path": "none", "source": "startup"}
    for name, groups in json.loads((folder / ".claude/settings.json").read_text())["hooks"].items():
        for hook in (h for g in groups for h in g["hooks"]):
            done = subprocess.run([install.shell(), "-c", hook["command"]], input=json.dumps({**event, "hook_event_name": name}), capture_output=True, text=True,
                                  encoding="utf-8", env={**os.environ, "CLAUDE_PROJECT_DIR": folder.as_posix()}, timeout=60)
            assert done.returncode == 0, (name, hook["command"], done.stderr)
            if name == "SessionStart":
                assert "No plan is open" in json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"]


@pytest.fixture
def author(tmp_path, monkeypatch):
    """A skill author's repo on this computer."""
    repo = tmp_path / "github" / "anna" / "skills"
    (repo / "skills/hello/scripts").mkdir(parents=True)
    (repo / "skills/hello/SKILL.md").write_text("---\nname: hello\n---\nHi")
    (repo / "skills/hello/scripts/a.py").write_text("1")
    (repo / "skills/other").mkdir()
    (repo / "skills/other/SKILL.md").write_text("other")
    (repo / "LICENSE").write_text("MIT")
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "x")
    git(repo, "config", "uploadpack.allowAnySHA1InWant", "true")
    git(repo, "config", "uploadpack.allowFilter", "true")
    source = {"repo": "anna/skills", "commit": git(repo, "rev-parse", "HEAD"), "license": "MIT", "license_file": "LICENSE", "author": "Anna"}
    monkeypatch.setattr(install, "catalog", lambda: {"sources": {"anna": source}, "skills": [
        {"name": n, "group": "g", "source": "anna", "path": f"skills/{n}", "about": n} for n in ("hello", "other")]})
    monkeypatch.setenv("KIT_SOURCE_BASE", (tmp_path / "github").as_uri())
    return repo


def test_skill_comes_with_licence_and_origin_and_goes_again(app, author):
    run(app, "--yes")
    assert run("skills", app, "hello", "--yes") == 0
    folder = app / ".claude/skills/hello"
    assert sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()) == ["LICENSE", "SKILL.md", "SOURCE.txt", "scripts/a.py"]
    assert "Author: Anna" in (folder / "SOURCE.txt").read_text()
    assert run("skills", app, "g", "--yes") == 0 and (app / ".claude/skills/other").exists()
    assert run("uninstall", app, "--yes") == 0 and git(app, "status", "--porcelain") == ""


def test_own_skill_with_the_same_name_stays(app, author, capsys):
    run(app, "--yes")
    (app / ".claude/skills/hello").mkdir()
    (app / ".claude/skills/hello/SKILL.md").write_text("mine")
    assert run("skills", app, "hello", "other", "--yes") == 1
    assert (app / ".claude/skills/hello/SKILL.md").read_text() == "mine" and (app / ".claude/skills/other").exists()
    assert "is yours" in capsys.readouterr().out


def test_wrong_name_and_missing_kit(app, author, capsys):
    assert run("skills", app, "hello", "--yes") == 1
    run(app, "--yes")
    assert run("skills", app, "helo", "--yes") == 1 and "did you mean: hello" in capsys.readouterr().err


def test_pick():
    items = [{"n": i} for i in range(1, 9)]
    assert [i["n"] for i in install.pick(items, "1 3, 5-7 99 x")] == [1, 3, 5, 6, 7]
    assert install.pick(items, "all") == items and install.pick(items, "") == []


def test_catalog():
    data = json.loads((REPO / "catalog.json").read_text(encoding="utf-8"))
    names = [s["name"] for s in data["skills"]]
    own = {p.name for p in (REPO / "template/.claude/skills").iterdir()}
    assert len(names) == len(set(names)) and not own & set(names)
    for skill in data["skills"]:
        source = data["sources"][skill["source"]]
        assert len(source["commit"]) == 40 and source["license"] and source["author"], skill
        assert ".." not in skill["path"] and "/" not in skill["name"] and "\\" not in skill["name"], skill
