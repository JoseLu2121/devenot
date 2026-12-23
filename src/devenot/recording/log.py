"""The ``process.jsonl`` file."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

LOG_NAME = "process.jsonl"

_VERSION = 1


@dataclass(frozen=True)
class ProcessEvent:
    """One change of one file.

    There is no date and no deleted text here on purpose. The repository may be
    public, and they would show when people work and what they decided not to say.
    """

    session: int
    #: Seconds since the session started.
    t: int
    file: str
    #: Size of the file in bytes.
    size: int
    #: Characters in a note, elements in a drawing, ``None`` if it is not known.
    added: int | None = None
    removed: int | None = None
    #: The copy of the file, only with `--replay`.
    copy: str | None = None

    def to_json(self) -> str:
        values = {
            "v": _VERSION,
            "session": self.session,
            "t": self.t,
            "file": self.file,
            "added": self.added,
            "removed": self.removed,
            "size": self.size,
            "copy": self.copy,
        }
        present = {key: value for key, value in values.items() if value is not None}
        return json.dumps(present, separators=(",", ":"), ensure_ascii=False)

    @classmethod
    def from_json(cls, line: str) -> ProcessEvent | None:
        """Read a line, or return ``None`` if it is damaged or from the future."""
        try:
            data = json.loads(line)
            if data["v"] != _VERSION:
                return None
            copy = data.get("copy")
            return cls(
                session=int(data["session"]),
                t=int(data["t"]),
                file=str(data["file"]),
                size=int(data["size"]),
                added=_optional_int(data.get("added")),
                removed=_optional_int(data.get("removed")),
                copy=None if copy is None else str(copy),
            )
        except (ValueError, KeyError, TypeError, OverflowError):
            return None


class ProcessLog:
    def __init__(self, folder: Path) -> None:
        self.path = folder / LOG_NAME

    def events(self) -> list[ProcessEvent]:
        try:
            text = self.path.read_text(encoding="utf-8", errors="replace")
        except FileNotFoundError:
            return []
        events = (ProcessEvent.from_json(line) for line in text.split("\n"))
        return [event for event in events if event is not None]

    def next_session(self) -> int:
        return max((event.session for event in self.events()), default=0) + 1

    def append(self, events: Iterable[ProcessEvent]) -> None:
        text = "".join(event.to_json() + "\n" for event in events)
        if self._ends_in_half_a_line():
            text = "\n" + text
        with self.path.open("a", encoding="utf-8", newline="\n") as file:
            file.write(text)

    def _ends_in_half_a_line(self) -> bool:
        try:
            data = self.path.read_bytes()
        except FileNotFoundError:
            return False
        return bool(data) and not data.endswith(b"\n")


def _optional_int(value: object) -> int | None:
    return None if value is None else int(value)  # type: ignore[call-overload]
