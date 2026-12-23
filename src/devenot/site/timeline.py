"""Which commits belong to each note."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from ..history import Commit, History
from ..notes import Note


class Timeline:
    def __init__(self, history: History, notes: Iterable[Note]) -> None:
        self.commits = history.commits()
        self._commits_of: dict[str, list[Commit]] = defaultdict(list)
        self._notes_of: dict[str, list[Note]] = defaultdict(list)
        notes = list(notes)
        by_id = {note.id.text: note for note in notes}
        for commit in self.commits:
            for note_id in dict.fromkeys(commit.note_ids):
                if note_id in by_id:
                    self._link(commit, by_id[note_id])
        for note in notes:
            if not self.commits_of(note):
                # Squashing in GitHub can leave the trailer in the middle of the
                # message, where Git does not see it.
                commit = history.commit_that_added(note.git_path)
                if commit is not None:
                    self._link(commit, note)

    def commits_of(self, note: Note) -> list[Commit]:
        return self._commits_of.get(note.id.text, [])

    def notes_of(self, commit: Commit) -> list[Note]:
        return self._notes_of.get(commit.hash, [])

    def _link(self, commit: Commit, note: Note) -> None:
        self._commits_of[note.id.text].append(commit)
        self._notes_of[commit.hash].append(note)
