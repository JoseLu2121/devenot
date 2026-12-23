"""Facts about a process log, without interpreting them."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..notes import NOTE_FILE
from .log import ProcessEvent

#: A longer time without changes does not count as active.
MAX_PAUSE = 120


@dataclass(frozen=True)
class ProcessSummary:
    sessions: int
    active_seconds: int
    changes: int
    chars_added: int
    chars_removed: int
    elements_added: int
    elements_removed: int
    #: Characters added or removed at once, whichever is more.
    largest_change: int

    @classmethod
    def of(cls, events: Sequence[ProcessEvent]) -> ProcessSummary:
        texts = [event for event in events if event.file == NOTE_FILE]
        drawings = [event for event in events if event.file != NOTE_FILE]
        return cls(
            sessions=len({event.session for event in events}),
            active_seconds=_active_seconds(events),
            changes=len(events),
            chars_added=sum(event.added or 0 for event in texts),
            chars_removed=sum(event.removed or 0 for event in texts),
            elements_added=sum(event.added or 0 for event in drawings),
            elements_removed=sum(event.removed or 0 for event in drawings),
            largest_change=max(
                (max(event.added or 0, event.removed or 0) for event in texts),
                default=0,
            ),
        )

    def facts(self) -> list[tuple[str, str]]:
        """The name and value of each fact, ready to show."""
        return [
            ("sessions", str(self.sessions)),
            ("active time", _duration(self.active_seconds)),
            ("changes", str(self.changes)),
            ("written", f"{self.chars_added} chars"),
            ("deleted", f"{self.chars_removed} chars"),
            ("largest single change", f"{self.largest_change} chars"),
            ("drawing elements added", str(self.elements_added)),
            ("drawing elements removed", str(self.elements_removed)),
        ]


def _active_seconds(events: Sequence[ProcessEvent]) -> int:
    total = 0
    last_time: dict[int, int] = {}
    for event in events:
        pause = event.t - last_time.get(event.session, 0)
        last_time[event.session] = event.t
        if 0 < pause <= MAX_PAUSE:
            total += pause
    return total


def _duration(seconds: int) -> str:
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours} h {minutes} min"
    return f"{minutes} min {seconds} s" if minutes else f"{seconds} s"
