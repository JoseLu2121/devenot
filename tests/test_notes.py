from __future__ import annotations

import pytest

from devenot.config import Config
from devenot.errors import DevenotError
from devenot.git import Git
from devenot.notes import NoteStore


@pytest.fixture
def store(bare_repo) -> NoteStore:
    return NoteStore(Git(bare_repo.root, bare_repo.env), Config())


def commit_all(repo):
    repo.git("add", "-A")
    repo.git("commit", "-qm", "x")


def test_active_note_without_commits(store):
    assert store.active() is None
    note = store.create("First")
    assert note.id.text == "001-first"
    assert store.active() == note


def test_active_until_it_is_in_head(bare_repo, store):
    note = store.create("First")
    bare_repo.git("add", "-A")
    assert store.active() == note
    commit_all(bare_repo)
    assert store.active() is None


def test_a_second_note_needs_the_first_one_committed(bare_repo, store):
    store.create("First")
    with pytest.raises(DevenotError, match="001-first"):
        store.create("Second")
    commit_all(bare_repo)
    assert store.create("Second").id.text == "002-second"


def test_number_follows_the_highest_one(bare_repo, store):
    bare_repo.write("docs/notes/1041-old/note.md")
    commit_all(bare_repo)
    assert store.create("New").id.text == "1042-new"


def test_several_active_notes(bare_repo, store):
    bare_repo.write("docs/notes/001-a/note.md")
    bare_repo.write("docs/notes/002-b/note.md")
    assert [note.id.text for note in store.all_active()] == ["001-a", "002-b"]
    with pytest.raises(DevenotError, match="001-a, 002-b"):
        store.active()


def test_other_folders_are_not_notes(bare_repo, store):
    bare_repo.write("docs/notes/drafts/note.md")
    bare_repo.write("docs/notes/003-file")
    (bare_repo.root / "docs/notes/004-no-note").mkdir()
    assert [note.id.text for note in store.all()] == ["004-no-note"]
    assert store.active() is None


def test_deleting_a_committed_note_does_not_activate_it(bare_repo, store):
    note = store.create("First")
    commit_all(bare_repo)
    note.path.unlink()
    assert store.active() is None


def test_drawings_never_overwrite(bare_repo, store, tmp_path):
    note = store.create("First")
    drawing = note.add_drawing("Mapa [1]")
    assert drawing.name == "mapa-1.excalidraw.svg"
    assert note.document.local_images == ["mapa-1.excalidraw.svg"]
    before = drawing.read_bytes()

    source = tmp_path / "Photo.PNG"
    source.write_bytes(b"png")
    with pytest.raises(DevenotError, match="already exists"):
        note.add_drawing("mapa 1", source)
    assert drawing.read_bytes() == before
    assert note.add_drawing("photo", source).name == "photo.png"
