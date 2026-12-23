"""What the editor can do with the files of the notes."""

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

#: The drawings that the canvas can edit without losing anything.
CANVAS_EXTENSION = ".excalidraw.svg"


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
    """Reads and writes notes for the pages that are open.

    It does not remember which note each page shows, so every call names its note.

    Every save says which version it is based on. If another program changed the
    file in the meantime, nothing is written until the user chooses.
    """

    def __init__(self, project: Project) -> None:
        self._project = Project(project.git.in_background())
        self._lock = threading.Lock()
        # Inside the Git directory, so that no commit can include half a file.
        self._temporary = project.git.git_path(f"devenot-save-{os.getpid()}")
        self._trash = project.git.git_path("devenot-trash")

    # Notes

    def create_note(self, title: str) -> str:
        with self._lock:
            return self._project.notes.create(title).id.text

    def read_note(self, note_id: str) -> dict[str, object]:
        note = self._note(note_id)
        text = Document(note.path.read_bytes())
        return {
            "id": note.id.text,
            "text": _decode(text.data),
            "version": text.version,
            "drawings": [path.name for path in note.drawings],
        }

    def is_committed(self, note_id: str) -> bool:
        active = self._project.notes.all_active()
        return all(note.id.text != note_id for note in active)

    def save_text(self, note_id: str, text: str, version: str | None) -> str:
        """Write the note. Without a version, replace whatever is on disk."""
        with self._lock:
            path = self._note(note_id).path
            if path.is_file() and b"\r\n" in path.read_bytes():
                text = text.replace("\n", "\r\n")
            return self._save(path, text.encode("utf-8"), version)

    # Drawings

    def create_canvas(self, note_id: str) -> str:
        with self._lock:
            note = self._note(note_id)
            # The names in the trash are taken, because their links may come back.
            trash = self._trash_of(note)
            used = {path.name for path in note.drawings}
            used |= {path.name for path in trash.iterdir()} if trash.is_dir() else set()
            names = ("canvas" if n == 1 else f"canvas-{n}" for n in count(1))
            name = next(name for name in names if f"{name}{CANVAS_EXTENSION}" not in used)
            return note.create_drawing(name).name

    def read_drawing(self, note_id: str, name: str) -> Document:
        return Document(_drawing(self._note(note_id), name).read_bytes())

    def save_canvas(
        self, note_id: str, name: str, svg: str, version: str | None
    ) -> str:
        data = svg.encode("utf-8")
        with self._lock:
            path = _drawing(self._note(note_id), name)
            if not name.endswith(CANVAS_EXTENSION) or element_ids(data) is None:
                raise DevenotError(f"{name} cannot be saved: it has no Excalidraw scene.")
            return self._save(path, data, version)

    def remove_drawing(self, note_id: str, name: str) -> None:
        """Take a drawing out of the note. It goes to the trash, not away."""
        with self._lock:
            note = self._note(note_id)
            path = _drawing(note, name)
            target = self._trash_of(note) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                older = (target.with_name(f"{name}.{number}") for number in count(1))
                target.rename(next(path for path in older if not path.exists()))
            shutil.move(path, target)

    def restore_drawing(self, note_id: str, name: str) -> None:
        with self._lock:
            note = self._note(note_id)
            trash = self._trash_of(note)
            names = {path.name for path in trash.iterdir()} if trash.is_dir() else set()
            if name not in names:
                raise DevenotError(f"{name} is not in the trash.")
            if (note.folder / name).exists():
                raise DevenotError(f"{name} already exists.")
            shutil.move(trash / name, note.folder / name)

    def _note(self, note_id: str) -> Note:
        note = self._project.notes.find(note_id)
        if note is None or not note.path.is_file():
            raise DevenotError(f"the note {note_id} does not exist.")
        return note

    def _trash_of(self, note: Note) -> Path:
        return self._trash / note.id.text

    def _save(self, path: Path, data: bytes, version: str | None) -> str:
        if version is not None:
            on_disk = Document(path.read_bytes()).version if path.is_file() else ""
            if on_disk != version:
                raise ConflictError(f"{path.name} was changed by another program.")
        self._temporary.write_bytes(data)
        shutil.move(self._temporary, path)
        return Document(data).version


def _drawing(note: Note, name: str) -> Path:
    # Only names from the folder are valid, so a request cannot leave it.
    for path in note.drawings:
        if path.name == name:
            return path
    raise DevenotError(f"{name} is not a drawing of this note.")


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError as error:
        raise DevenotError("save note.md as UTF-8 text to edit it here.") from error
