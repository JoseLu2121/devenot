from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from devenot.naming import NoteId
from devenot.notes import Note
from devenot.recording.log import ProcessEvent, ProcessLog
from devenot.recording.observer import NoteObserver, count_changes

TWO_SHAPES = Path(__file__).parent / "fixtures" / "two-shapes.excalidraw.svg"


@pytest.fixture
def note(tmp_path) -> Note:
    note = Note(NoteId.create(1, "one"), tmp_path, "docs/notes/001-one")
    note.path.write_text("hello world")
    return note


def poll(observer, **options):
    return [
        (change.file, change.added, change.removed)
        for change in observer.poll(**options)
    ]


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [
        ("", "abc", (3, 0)),
        ("abc", "abc", (0, 0)),
        ("aa", "aaa", (1, 0)),
        ("one two three", "one three four", (5, 4)),
        ("ñandú", "nandú", (1, 1)),
    ],
)
def test_count_changes(before, after, expected):
    assert count_changes(before, after) == expected


def test_big_texts_are_fast():
    before = "".join(f"line {number}\n" for number in range(3000))
    after = "x\n" + before.replace("line 1500\n", "") + "y\n"
    start = time.perf_counter()
    assert count_changes(before, after) == (4, 10)
    assert time.perf_counter() - start < 2


def test_note_changes(note):
    observer = NoteObserver(note)
    assert poll(observer) == []
    note.path.write_text("hello, world!")
    assert poll(observer) == [("note.md", 2, 0)]
    assert poll(observer) == []


def test_drawing_changes(note):
    observer = NoteObserver(note)
    drawing = note.add_drawing("map")
    assert poll(observer)[0] == ("map.excalidraw.svg", 0, 0)
    drawing.write_bytes(TWO_SHAPES.read_bytes())
    assert poll(observer) == [("map.excalidraw.svg", 2, 0)]


def test_image_without_scene_has_no_counts(note):
    observer = NoteObserver(note)
    (note.folder / "photo.png").write_bytes(b"data")
    assert poll(observer) == [("photo.png", None, None)]


def test_replacing_a_file_is_not_a_deletion(note):
    observer = NoteObserver(note)
    note.path.unlink()
    assert poll(observer) == []
    note.path.write_text("hello world!")
    assert poll(observer) == [("note.md", 1, 0)]


@pytest.mark.parametrize("content", [b"", b"hello \xc3"])
def test_half_written_note(note, content):
    observer = NoteObserver(note)
    note.path.write_bytes(content)
    assert poll(observer) == []
    note.path.write_text("hello world!")
    assert poll(observer) == [("note.md", 1, 0)]


def test_half_written_drawing(note):
    drawing = note.folder / "map.excalidraw.svg"
    data = TWO_SHAPES.read_bytes()
    drawing.write_bytes(data)
    observer = NoteObserver(note)
    drawing.write_bytes(data[:900])
    assert poll(observer) == []
    drawing.write_bytes(data)
    os.utime(drawing)
    assert poll(observer) == []


def test_real_deletion(note):
    observer = NoteObserver(note)
    note.path.unlink()
    assert poll(observer) == []
    assert poll(observer) == [("note.md", 0, 11)]
    assert poll(observer) == []


def test_final_poll_does_not_wait(note):
    observer = NoteObserver(note)
    note.path.write_text("")
    assert poll(observer, final=True) == [("note.md", 0, 11)]


def test_log_survives_damage(tmp_path):
    log = ProcessLog(tmp_path)
    assert log.next_session() == 1
    event = ProcessEvent(session=1, t=84, file="note.md", size=913, added=42, removed=7)
    log.append([event])
    assert log.path.read_text() == (
        '{"v":1,"session":1,"t":84,"file":"note.md","added":42,"removed":7,"size":913}\n'
    )
    with log.path.open("a") as file:
        file.write('[]\n{"v":9}\n{"v":1,"sess')
    log.append([event])
    assert log.events() == [event, event]
    assert log.next_session() == 2
