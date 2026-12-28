import json
import subprocess
import sys

import merge
import pytest
from conftest import REPO, git


class Pull:
    """A pull request #12 on a real git server; only GitHub's own answers are made up."""

    def __init__(self, folder, monkeypatch):
        self.folder, self.merged = folder, False
        self.view = {"state": "OPEN", "isDraft": False, "body": "", "author": {"login": "me"}, "reviews": [], "baseRefName": "main",
                     "statusCheckRollup": [{"name": "test", "conclusion": "SUCCESS"}]}
        real = merge.run

        def run(*command):
            if command[0] != "gh":
                return real(*command)
            if command[1:3] == ("repo", "view"):
                return json.dumps({"squashMergeAllowed": True, "mergeCommitAllowed": True})
            if command[1:3] == ("pr", "merge"):
                assert command[-1] == self.view["headRefOid"]
                self.merged = True
                return ""
            return json.dumps({**self.view, "state": "MERGED" if self.merged else self.view["state"]})

        monkeypatch.setattr(merge, "run", run)
        monkeypatch.chdir(folder)

    def change(self, **files):
        for name, text in files.items():
            path = self.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink() if text is None else path.write_text(text)
        git(self.folder, "add", "-A")
        git(self.folder, "commit", "-qm", "change")
        self.view["headRefOid"] = git(self.folder, "rev-parse", "HEAD")
        git(self.folder, "push", "-qf", "origin", "HEAD:refs/pull/12/head")
        return self


@pytest.fixture
def pull(project, monkeypatch):
    return Pull(project, monkeypatch)


def on_main(pull, files):
    git(pull.folder, "switch", "-q", "main")
    for name, text in files.items():
        (pull.folder / name).parent.mkdir(parents=True, exist_ok=True)
        (pull.folder / name).write_text(text)
    git(pull.folder, "add", "-A")
    git(pull.folder, "commit", "-qm", "base")
    git(pull.folder, "push", "-q", "origin", "main")
    git(pull.folder, "switch", "-q", "work")
    git(pull.folder, "merge", "-q", "main")


def test_harmless_change_merges(pull, capsys):
    pull.change(**{"src/style.css": "a{color:red}"})
    assert merge.main(["12"]) == 0 and pull.merged
    assert "Merged is not live" in capsys.readouterr().out


def test_dry_only_looks(pull):
    pull.change(**{"src/style.css": "a{}"})
    assert merge.main(["12", "--dry"]) == 0 and not pull.merged


@pytest.mark.parametrize("result", ["FAILURE", "", "CANCELLED", "TIMED_OUT"])
def test_tests_that_did_not_pass(pull, result):
    pull.change(**{"a.css": "x"}).view["statusCheckRollup"] = [{"name": "ok", "conclusion": "SUCCESS"}, {"name": "test", "conclusion": result, "status": "IN_PROGRESS"}]
    assert merge.main(["12"]) == 1 and not pull.merged


def test_local_result_counts_only_for_this_commit_and_these_commands(pull):
    on_main(pull, {".claude/kit.json": '{"checks": ["npm test"]}'})
    pull.change(**{"a.css": "x"}).view["statusCheckRollup"] = []
    assert merge.main(["12"]) == 1
    file = merge.result_file(pull.view["headRefOid"])
    file.parent.mkdir(exist_ok=True)
    file.write_text(json.dumps({"passed": True, "checks": ["true"]}))
    assert merge.main(["12"]) == 1  # its own, easier commands
    file.write_text(json.dumps({"passed": True, "checks": ["npm test"]}))
    assert merge.main(["12", "--dry"]) == 0
    pull.change(**{"b.css": "x"})
    assert merge.main(["12"]) == 1


@pytest.mark.parametrize("name", ["src/login.py", "db/migrations/2.sql", ".github/workflows/x.yml", "Dockerfile", "src/payment/pay.ts", ".claude/kit/guard.py"])
def test_risky_code_needs_a_review_of_the_newest_commit(pull, name):
    pull.change(**{name: "x"})
    for body in ("", "Reviewed by: none needed", "Reviewed by: Anna", "Reviewed by: Anna, commit 0000000", "Reviewed by: pending, commit {head}", "Reviewed by: <who>, commit {head}", "<!-- Reviewed by: Anna, commit {head} -->", "```\nReviewed by: Anna, commit {head}\n```"):
        pull.view["body"] = body.replace("{head}", pull.view["headRefOid"][:8])
        assert merge.main(["12"]) == 1, body
    pull.view["body"] = f"Text\r\n**Reviewed by:** Anna, commit {pull.view['headRefOid'][:8]}\r\n"
    assert merge.main(["12"]) == 0


def test_an_old_failure_is_not_hidden_by_a_job_of_the_same_name(pull):
    pull.change(**{"a.css": "x"}).view["statusCheckRollup"] = [{"name": "test", "conclusion": "FAILURE"}, {"name": "test", "conclusion": "SUCCESS"}]
    assert merge.main(["12"]) == 1


def test_asked_for_changes(pull):
    head = pull.change(**{"a.css": "x"}).view["headRefOid"]
    pull.view["body"] = f"Reviewed by: Bob, commit {head[:8]}"
    pull.view["reviews"] = [{"state": "CHANGES_REQUESTED", "author": {"login": "bob"}, "commit": {"oid": head}}]
    assert merge.main(["12"]) == 1
    pull.view["reviews"].append({"state": "APPROVED", "author": {"login": "bob"}, "commit": {"oid": head}})
    assert merge.main(["12"]) == 0


def test_approval_on_github(pull):
    pull.change(**{"src/login.py": "x"})
    head = pull.view["headRefOid"]
    pull.view["reviews"] = [{"state": "APPROVED", "author": {"login": "me"}, "commit": {"oid": head}}]
    assert merge.main(["12"]) == 1
    pull.view["reviews"] = [{"state": "APPROVED", "author": {"login": "anna"}, "commit": {"oid": "old"}}]
    assert merge.main(["12"]) == 1
    pull.view["reviews"][0]["commit"]["oid"] = head
    assert merge.main(["12"]) == 0


@pytest.mark.parametrize("name, before, after", [
    ("tests/test_a.py", "def test_a():\n    assert f() == 3\n", "def test_a():\n    f()\n"),
    ("tests/test_a.py", "def test_a():\n    assert f() == 3\n", None),
    ("src/a.test.ts", "it('x', () => { expect(a).toBe(1) })\n", "it.skip('x', () => { expect(a).toBe(1) })\n"),
    ("a_test.go", "func TestA(t *testing.T) {\n t.Fatal(1)\n}\n", "func helper() {}\n"),
    ("src/test/java/ATest.java", "@Test\nvoid a() { assertEquals(1, b()); }\n", "@Disabled\n@Test\nvoid a() { assertEquals(1, b()); }\n"),
    ("spec/a_spec.rb", "expect(a).to eq 1\n", "expect(a).to be\n")])
def test_weaker_test_needs_a_reason_and_a_review(pull, name, before, after):
    on_main(pull, {name: before})
    pull.change(**{name: after})
    assert merge.main(["12"]) == 1
    pull.view["body"] = f"Weakened-tests reason: old rule\nReviewed by: Anna, commit {pull.view['headRefOid'][:8]}"
    assert merge.main(["12"]) == 0


def test_new_or_moved_test_is_not_weaker(pull):
    on_main(pull, {"tests/test_a.py": "def test_a():\n    assert f()\n"})
    pull.change(**{"tests/test_a.py": "def test_b():\n    assert g()\n\n\nclass TestA:\n    def test_a():\n        assert f()\n"})
    assert merge.main(["12"]) == 0


def test_draft_and_wrong_words(pull):
    pull.change(**{"a.css": "x"}).view["isDraft"] = True
    assert merge.main(["12"]) == 1
    assert merge.main([]) == 2 and merge.main(["12", "--force"]) == 2


def test_first_test_command_only_once(tmp_path, capsys):
    import check
    file = tmp_path / "kit.json"
    file.write_text('{"checks": [], "protect_main": true}')
    assert check.first(file, "npm test") == 0 and json.loads(file.read_text()) == {"checks": ["npm test"], "protect_main": True}
    assert check.first(file, "true") == 1 and json.loads(file.read_text())["checks"] == ["npm test"]


def test_check_remembers_the_commit(project):
    def check():
        run = subprocess.run([sys.executable, str(REPO / "template/.claude/kit/check.py")], cwd=project, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        return run.returncode, run.stdout

    assert check()[0] == 1 and "no commands" in check()[1]
    (project / ".claude").mkdir()
    (project / ".claude/kit.json").write_text(json.dumps({"checks": ["git --version"]}))
    assert check()[0] == 1  # not committed yet
    git(project, "add", "-A")
    git(project, "commit", "-qm", "kit")
    assert check()[0] == 0
    file = project / ".git/workflow-kit" / f"{git(project, 'rev-parse', 'HEAD')}.json"
    assert json.loads(file.read_text())["passed"]
