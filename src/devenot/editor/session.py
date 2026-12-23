"""What the editor can do with the files of a note."""

from __future__ import annotations

import hashlib
import os
import shutil
import threading
from dataclasses import dataclass
from itertools import count
from pathlib import Path

from ..errors import DevenotError
from ..excalidraw import element_ids
from ..notes import Note
from ..project import Project

#: The drawings that the whiteboard can edit without losing anything.
BOARD_EXTENSION = ".excalidraw.svg"


class ConflictError(DevenotError):
    """The file changed on disk after the editor read it."""


@dataclass(frozen=True)
class Document:
    """The content of a file and the version that identifies it."""

    data: bytes

    @property
    def version(self) -> str:
        return hashlib.sha256(self.data).hexdigest()


class EditorSession:
    """One note, open in the browser.

    Every save says which version it is based on. If another program changed the
    file in the meantime, nothing is written until the user chooses.
    """

    def __init__(self, project: Project) -> None:
        self._project = Project(project.git.in_background())
        self._lock = threading.Lock()
        # Inside the Git directory, so that no commit can include half a file.
        self._temporary = project.git.git_path(f"devenot-save-{os.getpid()}")
        self._note = project.notes.active()

    @property
    def note(self) -> Note:
        if self._note is None:
            raise DevenotError("there is no open note; write a title first.")
        return self._note

    def create_note(self, title: str) -> None:
        with self._lock:
            self._note = self._project.notes.create(title)

    def state(self) -> dict[str, object]:
        if self._note is None:
            return {"note": None}
        text = Document(self.note.path.read_bytes())
        return {
            "note": {
                "id": self.note.id.text,
                "text": _decode(text.data),
                "version": text.version,
                "drawings": [path.name for path in self.note.drawings],
                "committed": self.is_committed(),
            }
        }

    def is_committed(self) -> bool:
        if self._note is None:
            return False
        active = self._project.notes.all_active()
        return all(note.id != self._note.id for note in active)

    def save_text(self, text: str, version: str | None) -> str:
        """Write the note. Without a version, replace whatever is on disk."""
        with self._lock:
            path = self.note.path
            if path.is_file() and b"\r\n" in path.read_bytes():
                text = text.replace("\n", "\r\n")
            return self._save(path, text.encode("utf-8"), version)

    def create_board(self) -> str:
        """Create an empty whiteboard with the first free name."""
        with self._lock:
            used = {path.name.partition(".")[0] for path in self.note.drawings}
            number = next(n for n in count(1) if f"board-{n}" not in used)
            return self.note.create_drawing(f"board {number}").name

    def read_drawing(self, name: str) -> Document:
        return Document(self._drawing(name).read_bytes())

    def save_board(self, name: str, svg: str, version: str | None) -> str:
        data = svg.encode("utf-8")
        with self._lock:
            path = self._drawing(name)
            if not name.endswith(BOARD_EXTENSION) or element_ids(data) is None:
                raise DevenotError(f"{name} cannot be saved: it has no Excalidraw scene.")
            return self._save(path, data, version)

    def _drawing(self, name: str) -> Path:
        # Only names from the folder are valid, so a request cannot leave it.
        for path in self.note.drawings:
            if path.name == name:
                return path
        raise DevenotError(f"{name} is not a drawing of this note.")

    def _save(self, path: Path, data: bytes, version: str | None) -> str:
        if version is not None:
            on_disk = Document(path.read_bytes()).version if path.is_file() else ""
            if on_disk != version:
                raise ConflictError(f"{path.name} was changed by another program.")
        self._temporary.write_bytes(data)
        shutil.move(self._temporary, path)
        return Document(data).version


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError as error:
        raise DevenotError("save note.md as UTF-8 text to edit it here.") from error
