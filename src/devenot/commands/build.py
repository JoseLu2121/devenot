"""``devenot build``."""

from __future__ import annotations

from argparse import ArgumentParser, Namespace
from pathlib import Path

from ..opener import open_page
from ..project import Project
from .base import Command, display_path


class BuildCommand(Command):
    name = "build"
    help = "generate a static website with the history and the notes"

    def configure(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "--output",
            type=Path,
            metavar="FOLDER",
            help="where to write it (default: _site, at the top of the repository)",
        )
        parser.add_argument(
            "--open", action="store_true", help="open it with your browser"
        )

    def run(self, args: Namespace) -> int:
        # The only command with a dependency, so it is not loaded for the others.
        from ..site.builder import SiteBuilder

        project = Project.discover()
        output = args.output or project.root / "_site"
        SiteBuilder(project, output).build()
        index = output / "index.html"
        print(display_path(index))
        if args.open:
            open_page(index.resolve().as_uri())
        return 0
