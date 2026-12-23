"""``devenot record`` and ``devenot process``."""

from __future__ import annotations

import signal
from argparse import ArgumentParser, Namespace

from ..errors import DevenotError
from ..notes import Note, NoteStore
from ..project import Project
from ..recording.log import ProcessLog
from ..recording.recorder import Recorder
from ..recording.summary import ProcessSummary
from .base import Command, warn


class RecordCommand(Command):
    name = "record"
    help = "log how the active note changes, until it is committed"

    def configure(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "--replay",
            action="store_true",
            help="also keep a copy of every version, including what you delete",
        )

    def run(self, args: Namespace) -> int:
        project = Project.discover()
        note = project.notes.active()
        if note is None:
            raise DevenotError(
                'there is no active note; run `devenot new note "Title"` first.'
            )
        if args.replay:
            warn(
                "--replay keeps every version of the note. What you delete will be "
                "published too, as soon as you push the commit."
            )
        recorder = Recorder(project, note, keep_copies=args.replay)
        # A KeyboardInterrupt could arrive between reading a change and writing it.
        signal.signal(signal.SIGINT, lambda *_: recorder.stop())
        print(f"Recording {note.id}. Press Ctrl+C to stop.", flush=True)
        recorder.run()
        print(f"\nRecording finished. Changes: {recorder.recorded}.")
        return 0


class ProcessCommand(Command):
    name = "process"
    help = "summarise how a note was written"

    def configure(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "note_id",
            nargs="?",
            metavar="ID",
            help="for example 001-slice-lost-its-gradient; by default, the active "
            "note or the last one",
        )

    def run(self, args: Namespace) -> int:
        note = self._choose(Project.discover().notes, args.note_id)
        events = ProcessLog(note.folder).events()
        if not events:
            raise DevenotError(
                f"{note.id} has no process log; run `devenot record` while you write."
            )
        print(note.id)
        for name, value in ProcessSummary.of(events).facts():
            print(f"  {name}: {value}")
        return 0

    @staticmethod
    def _choose(notes: NoteStore, note_id: str | None) -> Note:
        if note_id is not None:
            note = notes.find(note_id)
            if note is None:
                raise DevenotError(
                    f"{note_id} does not exist; use the full name of its folder."
                )
            return note
        existing = notes.all()
        if not existing:
            raise DevenotError(
                'there are no notes yet; run `devenot new note "Title"` first.'
            )
        return notes.active() or existing[-1]
