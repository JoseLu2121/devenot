"""The loop of `devenot record`."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from ..notes import Note
from ..project import Project
from .log import LOG_NAME, ProcessEvent, ProcessLog
from .observer import Change, NoteObserver

COPIES_FOLDER = "replay"

_SECONDS_BETWEEN_LOOKS = 1.0


class Recorder:
    """Writes one session of the process log, while the note is active."""

    def __init__(
        self,
        project: Project,
        note: Note,
        *,
        keep_copies: bool = False,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._project = Project(project.git.in_background())
        self._note = note
        self._keep_copies = keep_copies
        self._clock = clock
        self._stop = threading.Event()
        self._log = ProcessLog(note.folder)
        self._session = self._log.next_session()
        self._observer = NoteObserver(note)
        self._start = clock()
        self._pending: list[tuple[ProcessEvent, Change]] = []
        self.recorded = 0

    def run(self) -> None:
        """Record until the note is committed or someone calls ``stop``."""
        while self.step():
            if self._stop.wait(_SECONDS_BETWEEN_LOOKS):
                self._finish()
                return

    def stop(self) -> None:
        """Ask ``run`` to end once it has written the last changes."""
        self._stop.set()

    def step(self) -> bool:
        """Look once. Return ``False`` when there is nothing left to record."""
        if not self._is_active():
            return False
        self._look()
        if self._pending and not self._may_be_committing():
            self._write()
        return True

    def _finish(self) -> None:
        if self._is_active():
            self._look(final=True)
            self._write()

    def _is_active(self) -> bool:
        active = self._project.notes.all_active()
        return any(note.id == self._note.id for note in active)

    def _look(self, *, final: bool = False) -> None:
        seconds = int(self._clock() - self._start)
        for change in self._observer.poll(final=final):
            number = self.recorded + len(self._pending) + 1
            event = ProcessEvent(
                session=self._session,
                t=seconds,
                file=change.file,
                size=len(change.data or b""),
                added=change.added,
                removed=change.removed,
                copy=self._copy_name(change, number),
            )
            self._pending.append((event, change))

    def _copy_name(self, change: Change, number: int) -> str | None:
        if not self._keep_copies or change.data is None:
            return None
        return f"{COPIES_FOLDER}/{self._session:03d}-{number:05d}-{change.file}"

    def _may_be_committing(self) -> bool:
        """Would writing now leave a change out of a commit that is being made?

        `pre-commit` adds the whole folder, and the note is active until the commit
        exists. In between, the events wait: they are written if the commit is
        cancelled and the note changes again, and dropped if the commit is made.
        """
        git = self._project.git
        if git.git_path("index.lock").exists():
            return True
        own_files = (
            f"{self._note.git_folder}/{LOG_NAME}",
            f"{self._note.git_folder}/{COPIES_FOLDER}/",
        )
        unstaged = git.unstaged_files(self._note.git_folder)
        return all(path.startswith(own_files) for path in unstaged)

    def _write(self) -> None:
        for event, change in self._pending:
            if event.copy is not None and change.data is not None:
                path = self._note.folder / event.copy
                path.parent.mkdir(exist_ok=True)
                with path.open("xb") as file:
                    file.write(change.data)
        self._log.append(event for event, _ in self._pending)
        self.recorded += len(self._pending)
        self._pending.clear()
