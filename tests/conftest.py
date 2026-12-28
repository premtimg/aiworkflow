import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "template/.claude/kit")]
for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
    os.environ.pop(name, None)
os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t", PYTHONUTF8="1")


def git(folder: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True, stdin=subprocess.DEVNULL, text=True, encoding="utf-8").stdout.strip()


@pytest.fixture(scope="session")
def ready(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A project on branch `work` whose server already has a main branch. Only for reading; `project` is a copy to change."""
    base = tmp_path_factory.mktemp("ready")
    folder = base / "app"
    git(base, "init", "-q", "--bare", "server.git")
    git(base, "init", "-q", "app")
    git(folder, "symbolic-ref", "HEAD", "refs/heads/main")
    (folder / "a.txt").write_text("1")
    git(folder, "add", ".")
    git(folder, "commit", "-qm", "first")
    git(folder, "remote", "add", "origin", "../server.git")
    git(folder, "push", "-q", "origin", "HEAD")
    git(folder, "switch", "-qc", "work")
    return folder


@pytest.fixture
def project(ready: Path, tmp_path: Path) -> Path:
    shutil.copytree(ready.parent, tmp_path / "copy")
    git(tmp_path / "copy" / "app", "update-index", "-q", "--refresh")
    return tmp_path / "copy" / "app"
