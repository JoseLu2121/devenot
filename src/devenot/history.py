"""Reading commits and the notes they are linked to."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .git import Git
from .trailers import TRAILER_KEY

_FIELDS = ("%H", "%an", "%aI", "%s", "%b", f"%(trailers:key={TRAILER_KEY},valueonly)")

#: Other projects use "Note:" for plain sentences, and history cannot be changed,
#: so only the values that look like an ID count.
_REFERENCE = re.compile(r"[0-9]+-\S+")


@dataclass(frozen=True)
class Commit:
    hash: str
    author: str
    date: str  # ISO 8601
    subject: str
    body: str
    note_ids: tuple[str, ...]

    @property
    def short_hash(self) -> str:
        return self.hash[:7]


class History:
    def __init__(self, git: Git) -> None:
        self._git = git

    def commits(self, revision: str = "HEAD", *, limit: int = -1) -> list[Commit]:
        """Read the commits reachable from ``revision``, newest first."""
        return self._read(f"--max-count={limit}", revision, "--")

    def commit_that_added(self, path: str) -> Commit | None:
        found = self._read("--max-count=1", "--diff-filter=A", "HEAD", "--", path)
        return found[0] if found else None

    def _read(self, *args: str) -> list[Commit]:
        if not self._git.has_commits():
            return []
        out = self._git.output(
            "log",
            "-z",
            "--no-show-signature",
            "--encoding=UTF-8",
            "--format=" + "%x00".join(_FIELDS),
            *args,
        )
        values = out.split("\0")
        size = len(_FIELDS)
        records = (values[i : i + size] for i in range(0, len(values) - 1, size))
        return [_commit(*record) for record in records]


def _commit(
    hash_: str, author: str, date: str, subject: str, body: str, trailers: str
) -> Commit:
    values = (line.strip() for line in trailers.splitlines())
    note_ids = tuple(value for value in values if _REFERENCE.fullmatch(value))
    return Commit(hash_, author, date, subject, body.strip(), note_ids)
