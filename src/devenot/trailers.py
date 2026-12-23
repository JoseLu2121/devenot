"""The ``Note: <ID>`` trailer that links a commit with its note."""

from __future__ import annotations

import re
from pathlib import Path

from .git import Git

TRAILER_KEY = "Note"

_SCISSORS = re.compile(r"^.{1,8}? -{24} >8 -{24}$", re.MULTILINE)
#: A character that nobody types, so that no line is taken for a comment.
_NO_COMMENTS = "\x01"


class CommitMessage:
    """The message file that Git passes to the ``commit-msg`` hook."""

    def __init__(self, git: Git, path: Path, *, edited: bool) -> None:
        self._git = git
        self._path = path
        # Without an editor, as in `git commit -m "#12 fix"`, Git keeps the lines
        # that start with "#", so they are text and not comments.
        self._options = () if edited else ("-c", f"core.commentChar={_NO_COMMENTS}")

    def is_empty(self) -> bool:
        """Is there nothing left without comments? Git will cancel the commit."""
        text = self._path.read_text(encoding="utf-8", errors="surrogateescape")
        if not self._options:
            text = _SCISSORS.split(text, maxsplit=1)[0]
        return not self._git.output(
            *self._options, "stripspace", "--strip-comments", stdin=text
        )

    def link(self, note_id: str) -> None:
        self._git.output(
            *self._options,
            "interpret-trailers",
            "--in-place",
            "--no-divider",  # A "---" line in a commit message is just text.
            "--if-exists",
            "addIfDifferent",
            "--trailer",
            f"{TRAILER_KEY}: {note_id}",
            str(self._path),
        )


def linked_notes(git: Git, revision: str) -> list[str]:
    """Read the values of the ``Note:`` trailers of one commit."""
    out = git.output(
        "log", "-1", f"--format=%(trailers:key={TRAILER_KEY},valueonly)", revision, "--"
    )
    return [line.strip() for line in out.splitlines() if line.strip()]
