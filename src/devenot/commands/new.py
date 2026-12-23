"""``devenot new note`` and ``devenot new draw``."""

from __future__ import annotations

from argparse import ArgumentParser, Namespace
from pathlib import Path

from ..errors import DevenotError
from ..opener import open_drawing, open_note
from ..project import Project
from .base import Command, display_path


class NewNoteCommand(Command):
    name = "note"
    help = "create a note and make it the active one"

    def configure(self, parser: ArgumentParser) -> None:
        parser.add_argument("title")
        parser.add_argument(
            "--open", action="store_true", help="open it with $VISUAL or $EDITOR"
        )

    def run(self, args: Namespace) -> int:
        note = Project.discover().notes.create(args.title)
        print(display_path(note.path))
        if args.open:
            open_note(note.path)
        return 0


class NewDrawCommand(Command):
    name = "draw"
    help = "add a drawing to the active note"

    def configure(self, parser: ArgumentParser) -> None:
        parser.add_argument("drawing_name", metavar="name")
        parser.add_argument(
            "--from",
            dest="source",
            type=Path,
            metavar="PATH",
            help="copy an existing .svg or .png file",
        )
        parser.add_argument("--open", action="store_true", help="open it with `code`")

    def run(self, args: Namespace) -> int:
        note = Project.discover().notes.active()
        if note is None:
            raise DevenotError(
                'there is no active note; run `devenot new note "Title"` first.'
            )
        drawing = note.add_drawing(args.drawing_name, args.source)
        print(display_path(drawing))
        if args.open:
            open_drawing(drawing)
        return 0


class NewCommand(Command):
    name = "new"
    help = "create a note or a drawing"
    _children = (NewNoteCommand(), NewDrawCommand())

    def configure(self, parser: ArgumentParser) -> None:
        subparsers = parser.add_subparsers(required=True, metavar="{note,draw}")
        for child in self._children:
            child_parser = subparsers.add_parser(child.name, help=child.help)
            child.configure(child_parser)
            child_parser.set_defaults(child=child)

    def run(self, args: Namespace) -> int:
        return args.child.run(args)
