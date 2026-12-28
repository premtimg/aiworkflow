import json
import os

import chat
import pytest

PAGE = "# Plan\n\n## Goal\nA shop.\n\n## Parts\n- [x] 1. **Start page.** Finished.\n- [ ] 2. **Login page.** Finished when it works.\n  More about it.\n- [ ] 3. Send mails. Later.\n\n## Later\n- [ ] not a part\n"
DONE = PAGE.replace("- [ ] 2.", "- [x] 2.")


@pytest.fixture
def home(project, monkeypatch, tmp_path):
    monkeypatch.setattr(chat, "ROOT", project)
    monkeypatch.setattr(chat, "config", lambda: {"checks": ["x"]})
    monkeypatch.setattr(chat, "memory", lambda session: tmp_path / "memory" / f"{session}.json")
    real = chat.run
    monkeypatch.setattr(chat, "run", lambda *c, **k: "" if c[0] == "gh" else real(*c, **k))
    (project / "PLAN.md").write_text(PAGE, encoding="utf-8")
    return project


def event(home, tokens=0, **more):
    log = home / "log.jsonl"
    log.write_text(json.dumps({"type": "assistant", "message": {"usage": {"input_tokens": 5, "cache_read_input_tokens": tokens}}}) + "\n", encoding="utf-8")
    return {"session_id": "s", "transcript_path": str(log), "last_assistant_message": "", **more}


def test_parts():
    assert [(d, chat.title(p)) for d, p in chat.parts(PAGE)] == [(True, "Start page"), (False, "Login page"), (False, "Send mails")]
    assert "More about it" in chat.parts(PAGE)[1][1]
    assert chat.parts("") == []


def test_a_new_chat_knows_where_the_plan_is(home):
    text = chat.start(event(home, source="startup"))
    assert "1 of 3 parts are done" in text and "Login page" in text and "After that: Send mails" in text and "Branch work" in text
    assert "just shortened" in chat.start(event(home, source="compact"))
    (home / "PLAN.md").write_text("# Plan\n\n## Parts\n", encoding="utf-8")
    assert "No plan is open" in chat.start(event(home))


def test_a_new_chat_gets_the_memory(home):
    assert "memory" not in chat.start(event(home))
    (home / "docs/notes").mkdir(parents=True)
    (home / "docs/notes/index.md").write_text("# Notes\n\n- [[prices]]: always with VAT\n", encoding="utf-8")
    assert "1 pages" in chat.start(event(home)) and "always with VAT" in chat.start(event(home))


def test_says_once_when_a_part_is_done(home):
    chat.start(event(home))
    assert chat.stop(event(home, 80_000)) == {}
    (home / "PLAN.md").write_text(DONE, encoding="utf-8")
    assert chat.stop(event(home, 20_000)) == {}  # a short chat can simply go on
    said = chat.stop(event(home, 80_000))["systemMessage"]
    assert "Part 2 of 3 is done" in said and "continue" in said
    assert chat.stop(event(home, 80_000)) == {}


def test_says_when_everything_is_done(home):
    chat.start(event(home))
    (home / "PLAN.md").write_text(DONE.replace("- [ ] 3.", "- [x] 3."), encoding="utf-8")
    assert "Every part" in chat.stop(event(home, 80_000))["systemMessage"]


def test_hint_when_the_chat_is_long(home, monkeypatch):
    chat.start(event(home))
    assert "long" in chat.stop(event(home, 160_000))["systemMessage"]
    monkeypatch.setattr(chat, "config", lambda: {"chat_hints": False})
    chat.start(event(home, session_id="other"))
    assert chat.stop(event(home, 160_000, session_id="other")) == {}


def test_plan_is_asked_for_once(home):
    os.utime(home / "PLAN.md", (1, 1))
    chat.start(event(home))
    said = event(home, last_assistant_message="The pull request is merged.")
    assert chat.stop(said)["decision"] == "block" and chat.stop(said) == {}


def test_without_a_plan_nobody_is_bothered(home):
    (home / "PLAN.md").write_text("# Plan\n\n## Parts\n", encoding="utf-8")
    os.utime(home / "PLAN.md", (1, 1))
    chat.start(event(home))
    assert chat.stop(event(home, 80_000, last_assistant_message="The pull request is merged.")) == {}


def test_too_long_page(home):
    chat.start(event(home))
    (home / "PLAN.md").write_text(PAGE + "x" * 7000, encoding="utf-8")
    assert "limit" in chat.stop(event(home))["reason"]
