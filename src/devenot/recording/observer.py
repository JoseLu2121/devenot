"""Noticing what changes in the folder of a note.

This only reads the note and its drawings. It never looks at the keyboard, the
screen, the clipboard or any other program.
"""

from __future__ import annotations

from collections.abc import Hashable
from dataclasses import dataclass
from difflib import SequenceMatcher

from ..excalidraw import element_ids
from ..notes import NOTE_FILE, Note

#: Above this, comparing character by character is too slow.
_MAX_COMPARISONS = 1_000_000


@dataclass(frozen=True)
class Change:
    file: str
    #: The new content, or ``None`` if the file was deleted.
    data: bytes | None
    added: int | None
    removed: int | None


class NoteObserver:
    """Compares the files of a note with the last time it looked."""

    def __init__(self, note: Note) -> None:
        self._note = note
        self._signatures: dict[str, Hashable] = {}
        self._current: dict[str, bytes] = {}
        self._doubtful: set[str] = set()
        self._known = self._read()

    def poll(self, *, final: bool = False) -> list[Change]:
        """Return what changed since the last call.

        Editors may empty or replace a file while they save it. A file that looks
        half written is left for the next call, unless this one is ``final``.
        """
        current = self._read()
        changes = []
        for name in sorted(self._known.keys() | current.keys()):
            before, after = self._known.get(name), current.get(name)
            if before == after:
                self._doubtful.discard(name)
                continue
            is_first_time = name not in self._doubtful
            if not final and is_first_time and _looks_unfinished(name, before, after):
                self._doubtful.add(name)
                continue
            self._doubtful.discard(name)
            changes.append(_compare(name, before, after))
            if after is None:
                del self._known[name]
            else:
                self._known[name] = after
        return changes

    def _read(self) -> dict[str, bytes]:
        """Read the files, reusing the content of those that did not change."""
        contents = {}
        try:
            paths = [self._note.path, *self._note.drawings]
        except FileNotFoundError:
            paths = []
        for path in paths:
            try:
                stat = path.stat()
                signature = (stat.st_ino, stat.st_mtime_ns, stat.st_size)
                if self._signatures.get(path.name) != signature:
                    self._current[path.name] = path.read_bytes()
                    self._signatures[path.name] = signature
                contents[path.name] = self._current[path.name]
            except FileNotFoundError:
                continue
        return contents


def count_changes(before: str, after: str) -> tuple[int, int]:
    """Count the characters added and removed between two texts."""
    start = 0
    shortest = min(len(before), len(after))
    while start < shortest and before[start] == after[start]:
        start += 1
    end = 0
    while end < shortest - start and before[-1 - end] == after[-1 - end]:
        end += 1
    old: str | list[str] = before[start : len(before) - end]
    new: str | list[str] = after[start : len(after) - end]
    if len(old) * len(new) > _MAX_COMPARISONS:
        old = before.splitlines(keepends=True)
        new = after.splitlines(keepends=True)

    added = removed = 0
    matcher = SequenceMatcher(None, old, new, autojunk=False)
    for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
        if tag != "equal":
            removed += sum(map(len, old[old_start:old_end]))
            added += sum(map(len, new[new_start:new_end]))
    return added, removed


def _looks_unfinished(name: str, before: bytes | None, after: bytes | None) -> bool:
    if not after:
        return True
    if name == NOTE_FILE:
        try:
            after.decode("utf-8")
        except UnicodeDecodeError:
            return True
        return False
    return element_ids(after) is None and element_ids(before or b"") is not None


def _compare(name: str, before: bytes | None, after: bytes | None) -> Change:
    if name == NOTE_FILE:
        texts = [(data or b"").decode("utf-8", "replace") for data in (before, after)]
        return Change(name, after, *count_changes(*texts))
    old = frozenset() if before is None else element_ids(before)
    new = frozenset() if after is None else element_ids(after)
    if old is None or new is None:
        return Change(name, after, None, None)
    return Change(name, after, len(new - old), len(old - new))
