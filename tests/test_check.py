from __future__ import annotations

import pytest


@pytest.fixture
def linked(started):
    """A repository with a note that is linked to a commit."""
    started.new_note("One")
    started.stage()
    started.git("commit", "-qm", "x")
    return started


def problems(repo) -> list[str]:
    result = repo.devenot("check")
    lines = result.stderr.splitlines()
    assert result.returncode == (1 if lines else 0)
    return lines


def test_without_commits(repo):
    assert problems(repo) == []


def test_healthy_repository(linked):
    linked.stage("a", "a")
    linked.git("commit", "-qm", "x\n\nNote: this is a plain sentence")
    assert problems(linked) == []


def test_trailer_without_note(linked):
    linked.stage("a", "a")
    linked.git("commit", "-qm", "x", "--trailer", "Note: 009-gone")
    (line,) = problems(linked)
    assert "009-gone" in line
    assert linked.git("rev-parse", "HEAD")[:7] in line


def test_repeated_number(linked):
    linked.write("docs/notes/0001-other/note.md")
    (line,) = problems(linked)
    assert "001-one" in line
    assert "0001-other" in line


def test_missing_images(linked):
    linked.write("logo.png")
    linked.write(
        "docs/notes/001-one/note.md",
        "![ok](/logo.png) ![ok](../../../logo.png) ![bad](my%20map.svg) ![bad](/x.png)",
    )
    first, second = problems(linked)
    assert "my map.svg" in first
    assert "/x.png" in second


def test_folder_without_note(linked):
    (linked.root / "docs/notes/002-empty").mkdir()
    (line,) = problems(linked)
    assert "docs/notes/002-empty" in line


def test_lists_every_problem(linked):
    linked.write("docs/notes/001-other/note.md", "![x](x.png)")
    (linked.root / "docs/notes/002-empty").mkdir()
    assert len(problems(linked)) == 3


def test_shallow_clone(linked):
    source = linked.root.as_uri()
    linked.git("clone", "-q", "--depth=1", source, "../clone")
    clone = type(linked)(linked.root.parent / "clone", linked.env)
    (line,) = problems(clone)
    assert "shallow" in line
