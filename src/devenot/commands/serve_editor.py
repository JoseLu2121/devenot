"""``devenot serve-editor``, which only `devenot new --open` starts."""

from __future__ import annotations

from argparse import Namespace

from ..project import Project
from .base import Command


class ServeEditorCommand(Command):
    name = "serve-editor"

    def run(self, args: Namespace) -> int:
        from ..editor.background import BackgroundEditor

        BackgroundEditor(Project.discover()).serve()
        return 0
