"""``devenot hook``, which only the installed Git hooks call."""

from __future__ import annotations

from argparse import REMAINDER, ArgumentParser, Namespace

from ..hooks.handlers import HOOK_NAMES, HookHandlers
from ..project import Project
from .base import Command


class HookCommand(Command):
    name = "hook"

    def configure(self, parser: ArgumentParser) -> None:
        parser.add_argument("hook_name", choices=HOOK_NAMES)
        parser.add_argument("hook_args", nargs=REMAINDER)

    def run(self, args: Namespace) -> int:
        HookHandlers(Project.discover()).run(args.hook_name, args.hook_args)
        return 0
