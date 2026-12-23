from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from pathlib import Path

import pytest

from devenot.git import Git
from devenot.project import Project
from devenot.recording.log import ProcessEvent
from devenot.recording.recorder import Recorder
from devenot.recording.summary import ProcessSummary


class Session:
    """A recorder with its own clock, which advances 10 seconds in each step."""

    def __init__(self, repo, **options) -> None:
        self._now = 1000.0
        project = Project(Git(repo.root, repo.env))
        self.note = project.notes.all_active()[0]
        self._recorder = Recorder(
            project, self.note, clock=lambda: self._now, **options
        )

    def step(self) -> bool:
        self._now += 10
        return self._recorder.step()

    def write(self, text: str) -> None:
        self.note.path.write_text(text)

    def events(self) -> list[dict]:
        path = self.note.folder / "process.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()]


@pytest.fixture
def noted(started):
    started.new_note("One")
    return started


def test_records_and_resumes(noted):
    first = Session(noted)
    first.write("hello world")
    assert first.step()
    assert first.step()
    first.write("hello")
    first.step()
    second = Session(noted)
    second.write("hello!")
    second.step()
    events = second.events()
    assert [(e["session"], e["t"], e["removed"]) for e in events[1:]] == [
        (1, 30, 6),
        (2, 10, 0),
    ]
    assert set(events[0]) == {
        "v", "session", "t", "file", "added", "removed", "size",
    }  # fmt: skip


def test_no_dates_and_no_deleted_text(noted):
    session = Session(noted)
    session.write("my secret plan")
    session.step()
    session.write("nothing")
    session.step()
    text = (session.note.folder / "process.jsonl").read_text()
    assert "secret" not in text
    assert str(int(time.time()))[:6] not in text
    assert time.strftime("%Y") not in text


@pytest.mark.parametrize("args", [(), ("-a",), ("--", "code.py")])
def test_stops_after_the_commit_and_leaves_it_clean(noted, args):
    session = Session(noted)
    session.write("## Problem\nfirst")
    session.step()
    noted.stage()
    noted.git("commit", "-qm", "x", *args)
    assert not session.step()
    assert noted.status() == ""
    assert f"docs/notes/{session.note.id}/process.jsonl" in noted.files()


def test_does_not_write_in_the_middle_of_a_commit(noted):
    """The note is saved, and the commit starts before the recorder looks."""
    session = Session(noted)
    session.write("## Problem\nfirst")
    session.step()
    session.write("## Problem\nsecond")
    hook = noted.root / ".git/hooks/prepare-commit-msg"
    hook.write_text("#!/bin/sh\ntouch started\nwhile [ ! -e go ]; do sleep 0.02; done\n")
    hook.chmod(0o755)
    noted.stage()
    with open(noted.root / ".git/info/exclude", "a") as file:
        file.write("started\ngo\n")
    commit = subprocess.Popen(
        ["git", "commit", "-qm", "x"], cwd=noted.root, env=noted.env
    )
    deadline = time.monotonic() + 20
    while not (noted.root / "started").exists():
        assert time.monotonic() < deadline
        time.sleep(0.02)
    assert session.step()
    assert len(session.events()) == 1
    (noted.root / "go").touch()
    assert commit.wait(20) == 0
    assert not session.step()
    assert noted.status() == ""


def test_waiting_events_survive_a_cancelled_commit(noted):
    session = Session(noted)
    session.write("## Problem\nfirst")
    noted.git("add", "docs/notes")
    session.step()
    assert not (session.note.folder / "process.jsonl").exists()
    session.write("## Problem\nsecond")
    session.step()
    assert [event["t"] for event in session.events()] == [10, 20]


def test_deleted_drawing(noted):
    noted.devenot("new", "draw", "map")
    session = Session(noted)
    (session.note.folder / "map.excalidraw.svg").unlink()
    session.step()
    session.step()
    (event,) = session.events()
    assert (event["file"], event["size"]) == ("map.excalidraw.svg", 0)


def test_replay_keeps_copies(noted):
    session = Session(noted, keep_copies=True)
    session.write("first")
    session.step()
    session.write("second")
    session.step()
    copies = [event["copy"] for event in session.events()]
    folder: Path = session.note.folder
    assert [(folder / copy).read_text() for copy in copies] == ["first", "second"]


@pytest.mark.parametrize("delay", [0, 0.01, 0.02, 0.04, 0.3])
def test_command_ends_with_ctrl_c(noted, delay):
    process = subprocess.Popen(
        ["devenot", "record", "--replay"],
        cwd=noted.root,
        env=noted.env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    assert "001-one" in process.stdout.readline()
    noted.write("docs/notes/001-one/note.md", "text")
    time.sleep(delay)
    # Like a terminal, which also sends it to the children.
    os.killpg(process.pid, signal.SIGINT)
    out, err = process.communicate(timeout=20)
    assert process.returncode == 0, err
    assert "Changes: 1" in out
    assert "published" in err

    result = noted.devenot("process")
    assert "sessions: 1" in result.stdout
    assert "largest single change: " in result.stdout


def test_process_errors(started):
    assert "no notes yet" in started.devenot("process").stderr
    assert "no active note" in started.devenot("record").stderr
    started.new_note("One")
    assert "devenot record" in started.devenot("process", "001-one").stderr
    assert "009-x" in started.devenot("process", "009-x").stderr


def test_summary():
    def event(session, t, added, removed, file="note.md"):
        return ProcessEvent(session, t, file, 0, added, removed)

    summary = ProcessSummary.of(
        [
            event(1, 60, 10, 0),
            event(1, 180, 800, 5),
            event(1, 500, 1, 0),
            event(1, 501, 3, 1, "map.excalidraw.svg"),
            event(1, 502, None, None, "photo.png"),
            event(2, 5, 0, 20),
        ]
    )
    assert summary == ProcessSummary(
        sessions=2,
        active_seconds=60 + 120 + 1 + 1 + 5,
        changes=6,
        chars_added=811,
        chars_removed=25,
        elements_added=3,
        elements_removed=1,
        largest_change=800,
    )
    assert ("largest single change", "800 chars") in summary.facts()
    assert ("active time", "3 min 7 s") in summary.facts()
