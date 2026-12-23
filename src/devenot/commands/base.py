"""What every command has in common."""

from __future__ import annotations

import os
import sys
from abc import ABC, abstractmethod
from argparse import ArgumentParser, Namespace
from pathlib import Path


class Command(ABC):
    """A subcommand: its arguments and what it does."""

    name: str
    #: Left empty by internal commands, which `--help` does not list.
    help: str = ""

    def configure(self, parser: ArgumentParser) -> None:
        """Declare the arguments. By default there are none."""

    @abstractmethod
    def run(self, args: Namespace) -> int:
        """Do the work and return the exit code."""


def display_path(path: Path) -> str:
    """Write a path relative to the current folder, ready to copy."""
    return os.path.relpath(path)


def warn(message: str) -> None:
    print(f"devenot: {message}", file=sys.stderr)
