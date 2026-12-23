"""The ``devenot`` command line."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from . import __version__
from .commands.base import Command, warn
from .commands.build import BuildCommand
from .commands.check import CheckCommand
from .commands.hook import HookCommand
from .commands.init import InitCommand
from .commands.new import NewCommand
from .commands.open import OpenCommand
from .commands.record import ProcessCommand, RecordCommand
from .commands.serve_editor import ServeEditorCommand
from .commands.status import StatusCommand
from .errors import DevenotError

COMMANDS: tuple[Command, ...] = (
    InitCommand(),
    NewCommand(),
    OpenCommand(),
    StatusCommand(),
    CheckCommand(),
    RecordCommand(),
    ProcessCommand(),
    BuildCommand(),
    HookCommand(),
    ServeEditorCommand(),
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="devenot",
        description="Write a note while you work; the commit links it by itself.",
    )
    parser.add_argument(
        "--version", action="version", version=f"devenot {__version__}"
    )
    subparsers = parser.add_subparsers(required=True, metavar="command")
    for command in COMMANDS:
        texts = {"help": command.help} if command.help else {}
        subparser = subparsers.add_parser(command.name, **texts)
        command.configure(subparser)
        subparser.set_defaults(command=command)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.command.run(args)
    except DevenotError as error:
        warn(str(error))
    except OSError as error:
        warn(f"cannot access {error.filename or 'a file'}: {error.strerror}.")
    except KeyboardInterrupt:
        return 130
    return 1


if __name__ == "__main__":
    sys.exit(main())
