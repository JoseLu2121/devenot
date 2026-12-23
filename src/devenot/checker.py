"""The rules that `devenot check` verifies."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator

from .history import History
from .notes import NOTE_FILE, Note
from .project import Project


class Checker:
    def __init__(self, project: Project) -> None:
        self._project = project
        self._notes = project.notes.all()

    def problems(self) -> Iterator[str]:
        """Every problem found, each one with its solution."""
        yield from self._shallow_clone()
        yield from self._broken_trailers()
        yield from self._repeated_numbers()
        for note in self._notes:
            if note.path.is_file():
                yield from self._missing_images(note)
            else:
                yield f"{note.git_folder} has no {NOTE_FILE}; add it or remove the folder."

    def _shallow_clone(self) -> Iterator[str]:
        if self._project.git.is_shallow():
            yield (
                "this clone is shallow, so part of the history is missing; run "
                "`git fetch --unshallow`, or use `fetch-depth: 0` in GitHub Actions."
            )

    def _broken_trailers(self) -> Iterator[str]:
        existing = {note.id.text for note in self._notes}
        for commit in History(self._project.git).commits():
            for note_id in commit.note_ids:
                if note_id not in existing:
                    yield (
                        f"commit {commit.short_hash} links to {note_id}, which does "
                        "not exist; restore or rename its folder."
                    )

    def _repeated_numbers(self) -> Iterator[str]:
        by_number: dict[int, list[str]] = defaultdict(list)
        for note in self._notes:
            by_number[note.id.number].append(note.id.text)
        for names in by_number.values():
            if len(names) > 1:
                yield (
                    f"several notes have the same number ({', '.join(names)}); on the "
                    "branch that is not merged yet, rename the folder and amend the "
                    "trailer of its commit."
                )

    def _missing_images(self, note: Note) -> Iterator[str]:
        for image in note.document.local_images:
            # Like GitHub, take a leading "/" as the top of the repository.
            base = self._project.root if image.startswith("/") else note.folder
            if not (base / image.lstrip("/")).is_file():
                yield f"{note.git_path} shows {image}, which does not exist."
