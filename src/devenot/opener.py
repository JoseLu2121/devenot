"""Opening files in the user's own programs."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import webbrowser
from pathlib import Path

from .errors import DevenotError


def open_note(path: Path) -> None:
    """Open a note with ``$VISUAL`` or ``$EDITOR``."""
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR")
    if not editor:
        raise DevenotError(f"set $VISUAL or $EDITOR to open {path} with --open.")
    _run([*shlex.split(editor), str(path)])


def open_drawing(path: Path) -> None:
    """Open a drawing with Visual Studio Code."""
    code = shutil.which("code")
    if code is None:
        raise DevenotError(f"`code` was not found; open {path} by hand.")
    _run([code, str(path)])


def open_page(path: Path) -> None:
    """Open an HTML file with the default browser."""
    if not webbrowser.open(path.resolve().as_uri()):
        raise DevenotError(f"no browser was found; open {path} by hand.")


def _run(command: list[str]) -> None:
    try:
        subprocess.run(command, check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise DevenotError(f"cannot open the file: {error}") from error
