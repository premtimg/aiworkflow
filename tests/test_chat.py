import json
import os

import chat
import pytest

PAGE = "# Now\n\n## Jobs, in this order\n1. **Login page.** Finished when it works.\n   More about it.\n2. Send mails. Later.\n\n## Waiting\n1. not a job\n"


@pytest.fixture
def home(project, monkeypatch, tmp_path):
    monkeypatch.setattr(chat, "ROOT", project)
    monkeypatch.setattr(chat, "config", lambda: {"checks": ["x"]})
    monkeypatch.setattr(chat, "memory", lambda session: tmp_path / "memory" / f"{session}.json")
    real = chat.run
    monkeypatch.setattr(chat, "run", lambda *c, **k: "" if c[0] == "gh" else real(*c, **k))
    (project / "NOW.md").write_text(PAGE, encoding="utf-8")
    return project


def event(home, tokens=0, **more):
    log = home / "log.jsonl"
    log.write_text(json.dumps({"type": "assistant", "message": {"usage": {"input_tokens": 5, "cache_read_input_tokens": tokens}}}) + "\n", encoding="utf-8")
    return {"session_id": "s", "transcript_path": str(log), "last_assistant_message": "", **more}


def test_jobs():
    assert [chat.title(j) for j in chat.jobs(PAGE)] == ["Login page", "Send mails"]
    assert "More about it" in chat.jobs(PAGE)[0]
    assert chat.jobs("") == []


def test_start_tells_the_first_job_and_the_facts(home):
    text = chat.start(event(home, source="startup"))
    assert "Login page" in text and "Then: Send mails" in text and "Branch work" in text and "shortened" not in text
    assert "just shortened" in chat.start(event(home, source="compact"))


def test_hint_when_the_job_is_gone_only_once(home):
    chat.start(event(home))
    assert chat.stop(event(home, 80_000)) == {}
    (home / "NOW.md").write_text(PAGE.replace("1. **Login page.** Finished when it works.\n   More about it.\n", ""), encoding="utf-8")
    assert "finished" in chat.stop(event(home, 80_000))["systemMessage"]
    assert chat.stop(event(home, 80_000)) == {}


def test_hint_when_the_chat_is_full(home, monkeypatch):
    chat.start(event(home))
    assert "160k" in chat.stop(event(home, 160_000))["systemMessage"]
    monkeypatch.setattr(chat, "config", lambda: {"chat_hints": False})
    chat.start(event(home, session_id="other"))
    assert chat.stop(event(home, 160_000, session_id="other")) == {}


def test_now_page_is_asked_for_once(home):
    os.utime(home / "NOW.md", (1, 1))
    chat.start(event(home))
    said = event(home, last_assistant_message="The pull request is merged.")
    assert chat.stop(said)["decision"] == "block" and chat.stop(said) == {}


def test_too_long_page(home):
    chat.start(event(home))
    (home / "NOW.md").write_text(PAGE + "x" * 4000, encoding="utf-8")
    assert "limit" in chat.stop(event(home))["reason"]
