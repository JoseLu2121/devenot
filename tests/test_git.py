from __future__ import annotations

import pytest

from devenot.errors import DevenotError
from devenot.git import Git


@pytest.fixture
def git(bare_repo) -> Git:
    return Git(bare_repo.root, bare_repo.env)


def test_repository_without_commits(git):
    assert not git.has_commits()
    assert git.files_in_head("docs/notes") == []
    assert not git.has_staged_changes()


def test_lists_committed_files_relative_to_the_folder(bare_repo, git):
    bare_repo.stage("mis notas/ñandú/a b.md")
    bare_repo.git("commit", "-qm", "x")
    assert git.files_in_head("mis notas") == ["ñandú/a b.md"]


def test_index_queries(bare_repo, git):
    bare_repo.write("[a].txt")
    assert not git.is_in_index("[a].txt")
    git.add("[a].txt")
    assert git.is_in_index("[a].txt")
    assert git.has_staged_changes()


def test_discovers_the_top_folder(bare_repo, monkeypatch):
    folder = bare_repo.root / "a" / "b"
    folder.mkdir(parents=True)
    assert Git.discover(folder).root == bare_repo.root.resolve()


def test_outside_a_repository(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    with pytest.raises(DevenotError, match="git init"):
        Git.discover(tmp_path)
