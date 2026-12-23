"""Real temporary repositories. Git is never simulated."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

FILLED_SECTION = "## Problem\nThe slice did not keep its link to the graph.\n"


class Repo:
    """A Git repository on disk, driven through real processes."""

    def __init__(self, root: Path, env: dict[str, str]) -> None:
        self.root = root
        self.env = env

    def run(
        self, *args: str, cwd: Path | None = None, **env: str
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            args,
            cwd=cwd or self.root,
            env={**self.env, **env},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def git(self, *args: str, **env: str) -> str:
        result = self.run("git", *args, **env)
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout

    def devenot(
        self, *args: str, cwd: Path | None = None, **env: str
    ) -> subprocess.CompletedProcess[str]:
        return self.run("devenot", *args, cwd=cwd, **env)

    def write(self, path: str, text: str = "content\n") -> Path:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def stage(self, path: str = "code.py", text: str = "content\n") -> None:
        self.write(path, text)
        self.git("add", "--", path)

    # Facts about the repository

    def status(self) -> str:
        return self.git("status", "--porcelain")

    def message(self, revision: str = "HEAD") -> str:
        return self.git("log", "-1", "--format=%B", revision).strip()

    def trailers(self, revision: str = "HEAD") -> list[str]:
        out = self.git(
            "log", "-1", "--format=%(trailers:key=Note,valueonly)", revision
        )
        return out.split()

    def files(self, revision: str = "HEAD") -> set[str]:
        out = self.git(
            "show", "--format=", "--name-only", "-z", "--no-renames", revision
        )
        return {name for name in out.split("\0") if name}

    def commit_count(self) -> int:
        result = self.run("git", "rev-list", "--count", "HEAD")
        return int(result.stdout) if result.returncode == 0 else 0

    # Notes

    def new_note(self, title: str = "Lost gradient", *, filled: bool = True) -> str:
        """Create a note with devenot and return its ID."""
        result = self.devenot("new", "note", title)
        assert result.returncode == 0, result.stderr
        note = (self.root / result.stdout.strip()).parent
        if filled:
            self.fill(note)
        return note.name

    @staticmethod
    def fill(note: Path) -> None:
        path = note / "note.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(
            text.replace("## Problem\n", FILLED_SECTION), encoding="utf-8"
        )


@pytest.fixture
def make_repo(tmp_path: Path):
    """Build isolated repositories that ignore the developer's own Git config."""
    home = tmp_path / "home"
    home.mkdir()
    config = home / "gitconfig"
    config.write_text(
        "[user]\n\tname = Test\n\temail = test@example.com\n"
        "[init]\n\tdefaultBranch = main\n",
        encoding="utf-8",
    )
    env = {key: value for key, value in os.environ.items() if key[:4] != "GIT_"}
    env.pop("VISUAL", None)
    env.pop("EDITOR", None)
    env |= {
        "PATH": f"{Path(sys.executable).parent}{os.pathsep}{env['PATH']}",
        "HOME": str(home),
        "GIT_CONFIG_GLOBAL": str(config),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_EDITOR": "true",
    }

    def make(name: str = "repo") -> Repo:
        root = tmp_path / name
        root.mkdir(parents=True)
        repo = Repo(root, env)
        repo.git("init", "-q")
        return repo

    return make


@pytest.fixture
def bare_repo(make_repo) -> Repo:
    """A repository without commits and without devenot."""
    return make_repo()


@pytest.fixture
def repo(bare_repo: Repo) -> Repo:
    """A repository without commits where `devenot init` was run."""
    result = bare_repo.devenot("init")
    assert result.returncode == 0, result.stderr
    return bare_repo


@pytest.fixture
def started(repo: Repo) -> Repo:
    """An initialised repository with one commit and a clean status."""
    repo.stage("README.md")
    repo.git("commit", "-qm", "chore: first commit")
    assert repo.status() == ""
    return repo
