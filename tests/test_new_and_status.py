from __future__ import annotations

import pytest

from devenot.config import CONFIG_NAME, DEFAULT_CONFIG


@pytest.fixture
def repo(bare_repo):
    bare_repo.write(CONFIG_NAME, DEFAULT_CONFIG)
    return bare_repo


def assert_fails(result, *words):
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.startswith("devenot: ")
    assert result.stderr.count("\n") == 1
    for word in words:
        assert word in result.stderr


def test_note_and_drawings(repo):
    result = repo.devenot("new", "note", "Slice lost its gradient")
    assert result.stdout == "docs/notes/001-slice-lost-its-gradient/note.md\n"
    result = repo.devenot("new", "draw", "shared memory")
    drawing = "docs/notes/001-slice-lost-its-gradient/shared-memory.excalidraw.svg"
    assert result.stdout == drawing + "\n"
    note = (repo.root / drawing).with_name("note.md").read_text()
    assert note.endswith("\n\n![shared memory](shared-memory.excalidraw.svg)\n")


def test_draw_without_note(repo):
    assert_fails(repo.devenot("new", "draw", "x"), "devenot new note")


def test_second_note(repo):
    repo.new_note("One")
    assert_fails(repo.devenot("new", "note", "Two"), "001-one")


def test_draw_from_file(repo):
    repo.new_note("One")
    repo.write("my image.excalidraw.png", "data")
    folder = repo.root / "sub"
    folder.mkdir()
    result = repo.devenot(
        "new", "draw", "copy", "--from", "../my image.excalidraw.png", cwd=folder
    )
    assert result.stdout == "../docs/notes/001-one/copy.excalidraw.png\n"
    assert (folder / result.stdout.strip()).read_text() == "data"
    assert_fails(repo.devenot("new", "draw", "y", "--from", "no.png"), "no.png")
    assert_fails(repo.devenot("new", "draw", "y", "--from", CONFIG_NAME), ".svg")


def test_open(repo):
    editor = repo.write("my editor", '#!/bin/sh\necho "$1:$2" > opened\n')
    editor.chmod(0o755)
    result = repo.devenot("new", "note", "One", "--open", VISUAL="'./my editor' -w")
    assert result.returncode == 0, result.stderr
    opened = (repo.root / "opened").read_text().strip()
    assert opened == f"-w:{(repo.root / result.stdout.strip()).resolve()}"


def test_open_without_editor_keeps_the_note(repo):
    result = repo.devenot("new", "note", "One", "--open")
    assert result.returncode == 1
    assert "$EDITOR" in result.stderr
    assert (repo.root / result.stdout.strip()).exists()


def test_status(repo):
    result = repo.devenot("status")
    assert result.returncode == 0
    assert "No active note" in result.stdout
    note = repo.new_note("One")
    repo.devenot("new", "draw", "map")
    out = repo.devenot("status").stdout
    assert note in out
    assert "map.excalidraw.svg" in out
    assert "Cause" in out
    assert "Problem" not in out
    repo.write("docs/notes/002-two/note.md")
    out = repo.devenot("status").stdout
    assert "001-one" in out
    assert "002-two" in out


def test_without_config(bare_repo):
    assert_fails(bare_repo.devenot("status"), "devenot init")
