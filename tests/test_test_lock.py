import pytest
import test_lock


@pytest.fixture
def locked(project, monkeypatch, tmp_path):
    monkeypatch.setattr(test_lock, "LOCKS", tmp_path / "locks")
    monkeypatch.chdir(project)
    (project / "test_x.py").write_text("assert 1\n")
    test_lock.command_line(["lock", "test_x.py"])
    return project


def event(folder, name, given, helper=True, kind="PreToolUse"):
    return {"cwd": str(folder), "tool_name": name, "tool_input": given, "hook_event_name": kind, **({"agent_id": "h"} if helper else {})}


def test_a_helper_cannot_change_the_test(locked):
    assert test_lock.hook_reason(event(locked, "Edit", {"file_path": "test_x.py"}))
    assert not test_lock.hook_reason(event(locked, "Edit", {"file_path": "app.py"}))
    assert not test_lock.hook_reason(event(locked, "Edit", {"file_path": "test_x.py"}, helper=False))
    assert test_lock.hook_reason(event(locked, "Bash", {"command": "python .claude/kit/test_lock.py unlock"}))


def test_a_change_by_any_command_is_seen(locked):
    after = event(locked, "Bash", {"command": "sed -i s/1/0/ test_x.py"}, kind="PostToolUse")
    assert not test_lock.hook_reason(after)
    assert test_lock.command_line(["check"]) == 0
    (locked / "test_x.py").write_text("assert 0\n")
    assert "changed locked tests" in test_lock.hook_reason(after)
    assert test_lock.command_line(["check"]) == 1
    test_lock.command_line(["unlock"])
    assert not test_lock.hook_reason(after)
