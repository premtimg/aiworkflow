import json
import subprocess
import sys

import pytest
from conftest import REPO
from done_check import claims_done, needs_check


def owner(text="do it"):
    return {"type": "user", "message": {"content": text}}


def say(text):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}


def call(name, given, result="", error=False, number=[0]):
    number[0] += 1
    return [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": number[0], "name": name, "input": given}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": number[0], "content": result, "is_error": error}]}}]


def edit(path="app.py"):
    return call("Edit", {"file_path": path})


def shell(command, result="", error=False):
    return call("Bash", {"command": command}, result, error)


@pytest.mark.parametrize("path", ["a.py", "a.tsx", "a.go", "a.rs", "a.java", "a.php", "a.vue", "a.rb", "a.swift", "a.kt", "a.cs", "a.svelte", "a.sql", "a.dart"])
def test_code_without_a_test_is_sent_back(path):
    assert needs_check([owner(), *edit(path), say("Done.")], [])


@pytest.mark.parametrize("path", ["README.md", "notes.txt", "logo.png"])
def test_text_needs_no_test(path):
    assert not needs_check([owner(), *edit(path), say("Done.")], [])


@pytest.mark.parametrize("command", ["python -m pytest -q", "npx vitest run", "jest", "pnpm test", "yarn test --ci", "npx playwright test", "bun test", "npx tsc --noEmit", "npx vite build",
                                     "npm run build", "go test ./...", "cargo test", "mvn -q test", "./gradlew test", "dotnet test", "bundle exec rspec", "vendor/bin/phpunit", "make test",
                                     "cd app && npm test", "python .claude/kit/check.py", "flutter test", "swift test", "mix test", "uv run pytest"])
def test_a_passing_check_counts(command):
    assert not needs_check([owner(), *edit(), *shell(command, "ok"), say("Done.")], [])


@pytest.mark.parametrize("result, error", [("1 failed, 3 passed", False), ("", True), ("--- FAIL: TestX", False), ("src/a.ts(1,2): error TS2322", False), ("collected 0 items", False),
                                           ("Tests: 2 failed", False)])
def test_a_failing_or_empty_check_does_not(result, error):
    assert needs_check([owner(), *edit(), *shell("npm test", result, error), say("All fixed.")], [])


def test_order_counts():
    assert needs_check([owner(), *shell("npm test", "ok"), *edit(), say("Done.")], [])
    assert not needs_check([owner(), *shell("sed -i s/a/b/ x.py && pytest", "3 passed"), say("Done.")], [])
    assert needs_check([owner(), *shell("pytest && sed -i s/a/b/ x.py", "3 passed"), say("Done.")], [])
    assert not needs_check([owner(), *edit(), owner("thanks"), say("Done.")], [])


def test_own_command_from_the_settings():
    entries = [owner(), *edit(), *shell("./verify-all --fast", "fine"), say("Done.")]
    assert needs_check(entries, []) and not needs_check(entries, ["./verify-all"])


def test_talking_about_a_test_is_no_test():
    assert needs_check([owner(), *edit(), *shell('echo "pytest: 3 passed"', "pytest: 3 passed"), say("Done.")], [])


@pytest.mark.parametrize("reply, claims", [("Done.", True), ("The bug is fixed.", True), ("It is not finished yet.", False), ("NOT VERIFIED: the login is implemented, no test ran.", False),
                                           ("Once that is done, tell me.", False), ("I changed two files.", False)])
def test_words(reply, claims):
    assert claims_done(reply) is claims


def test_as_a_hook(tmp_path):
    log = tmp_path / "chat.jsonl"
    log.write_text("\n".join(json.dumps(e) for e in [owner(), *edit()]), encoding="utf-8")

    def hook(**more):
        event = {"transcript_path": str(log), "last_assistant_message": "Done.", **more}
        return subprocess.run([sys.executable, str(REPO / "template/.claude/kit/done_check.py")], input=json.dumps(event), capture_output=True, text=True).stdout

    assert json.loads(hook())["decision"] == "block"
    assert hook(stop_hook_active=True) == "" and hook(transcript_path="missing") == ""
