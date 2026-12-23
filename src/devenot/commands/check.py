"""``devenot check``."""

from __future__ import annotations

from argparse import Namespace

from ..checker import Checker
from ..project import Project
from .base import Command, warn


class CheckCommand(Command):
    name = "check"
    help = "look for broken links between commits, notes and images"

    def run(self, args: Namespace) -> int:
        problems = list(Checker(Project.discover()).problems())
        for problem in problems:
            warn(problem)
        if not problems:
            print("No problems found.")
        return 1 if problems else 0
