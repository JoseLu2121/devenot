"""``devenot build``."""

from __future__ import annotations

from argparse import ArgumentParser, Namespace
from pathlib import Path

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

    def run(self, args: Namespace) -> int:
        # The only command with a dependency, so it is not loaded for the others.
        from ..site.builder import SiteBuilder

        project = Project.discover()
        output = args.output or project.root / "_site"
        SiteBuilder(project, output).build()
        print(display_path(output / "index.html"))
        return 0
