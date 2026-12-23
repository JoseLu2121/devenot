"""``devenot open``."""

from __future__ import annotations

from argparse import ArgumentParser, Namespace

from ..errors import DevenotError
from ..notes import Note
from ..opener import open_page
from ..project import Project
from .base import Command, warn


class OpenCommand(Command):
    name = "open"
    help = "write and draw a note in the browser"

    def configure(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "note_id",
            nargs="?",
            metavar="ID",
            help="the note or its number, such as 001; by default, the active note "
            "or a new one",
        )

    def run(self, args: Namespace) -> int:
        project = Project.discover()
        notes = project.notes
        note = notes.active() if args.note_id is None else notes.choose(args.note_id)
        open_editor(project, note)
        return 0


def open_editor(project: Project, note: Note | None) -> None:
    """Open the page of a note, or the one that asks for the title of a new one."""
    # Commits also load this module, and they do not need a web server.
    from ..editor.background import BackgroundEditor

    url = BackgroundEditor(project).start(note)
    print(f"{note.id if note else 'The editor'} is open in {url}")
    print("The editor stops by itself when you close the page.")
    try:
        open_page(url)
    except DevenotError as error:
        warn(str(error))
