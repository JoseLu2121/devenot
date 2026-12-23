"""``devenot status``."""

from __future__ import annotations

from argparse import Namespace

from ..notes import Note
from ..project import Project
from .base import Command, display_path


class StatusCommand(Command):
    name = "status"
    help = "show the active note and what is still empty"

    def run(self, args: Namespace) -> int:
        notes = Project.discover().notes.all_active()
        if not notes:
            print('No active note. Start one with `devenot new note "Title"`.')
        elif len(notes) == 1:
            self._describe(notes[0])
        else:
            print("Several active notes; commits are blocked until only one is left:")
            for note in notes:
                print(f"  {display_path(note.folder)}")
        return 0

    @staticmethod
    def _describe(note: Note) -> None:
        print(f"Active note: {note.id}")
        print(f"  {display_path(note.path)}")
        print("Drawings:")
        for drawing in note.drawings:
            print(f"  {display_path(drawing)}")
        if not note.drawings:
            print("  none")
        print("Empty sections:")
        for section in note.document.empty_sections:
            print(f"  {section}")
        if not note.document.empty_sections:
            print("  none")
