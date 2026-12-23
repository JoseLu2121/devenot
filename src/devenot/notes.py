"""Notes on disk, and the central rule: which one is active.

The active note is the one whose ``note.md`` is not in ``HEAD`` yet. It is always
worked out from Git and never stored, so a cancelled commit needs no clean-up.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from .config import Config
from .document import NoteDocument
from .errors import DevenotError
from .excalidraw import empty_drawing
from .git import Git
from .naming import NoteId, slugify

NOTE_FILE = "note.md"

#: Longest first, so that `.excalidraw.svg` is not taken for a plain `.svg`.
DRAWING_EXTENSIONS = (".excalidraw.svg", ".excalidraw.png", ".svg", ".png")


def drawing_extension(name: str) -> str | None:
    """Return the full extension of a drawing, or ``None`` for other files."""
    lowered = name.lower()
    return next((ext for ext in DRAWING_EXTENSIONS if lowered.endswith(ext)), None)


@dataclass(frozen=True)
class Note:
    """One ``NNN-slug`` folder."""

    id: NoteId
    folder: Path
    #: The folder as Git names it, relative to the top of the repository.
    git_folder: str

    @property
    def path(self) -> Path:
        return self.folder / NOTE_FILE

    @property
    def git_path(self) -> str:
        return f"{self.git_folder}/{NOTE_FILE}"

    @cached_property
    def document(self) -> NoteDocument:
        try:
            return NoteDocument(self.path.read_text(encoding="utf-8"))
        except UnicodeDecodeError as error:
            raise DevenotError(f"save {self.git_path} as UTF-8 text.") from error

    @property
    def drawings(self) -> list[Path]:
        return sorted(
            path
            for path in self.folder.iterdir()
            if path.is_file() and drawing_extension(path.name)
        )

    def add_drawing(self, name: str, source: Path | None = None) -> Path:
        """Create a drawing, or copy ``source``, and link it from the note."""
        drawing = self.create_drawing(name, source)
        self._append_image(name, drawing.name)
        return drawing

    def create_drawing(self, name: str, source: Path | None = None) -> Path:
        """Like ``add_drawing``, but without changing the text of the note."""
        slug = slugify(name)
        for existing in self.drawings:
            extension = drawing_extension(existing.name) or ""
            if existing.name[: -len(extension)].lower() == slug:
                raise DevenotError(
                    f"{self.git_folder}/{existing.name} already exists; "
                    "choose another name."
                )

        extension = ".excalidraw.svg"
        if source is not None:
            extension = _extension_of_source(source)
        target = self.folder / f"{slug}{extension}"
        with target.open("xb") as file:
            if source is None:
                file.write(empty_drawing().encode("utf-8"))
            else:
                with source.open("rb") as original:
                    shutil.copyfileobj(original, file)
        return target

    def _append_image(self, name: str, file_name: str) -> None:
        alt = " ".join(name.split())
        for character in "\\[]":
            alt = alt.replace(character, f"\\{character}")
        ends_with_newline = self.path.read_bytes().endswith(b"\n")
        with self.path.open("a", encoding="utf-8") as file:
            file.write("\n" if ends_with_newline else "\n\n")
            file.write(f"![{alt}]({file_name})\n")


class NoteStore:
    """All the notes of a repository."""

    def __init__(self, git: Git, config: Config) -> None:
        self._git = git
        self._git_folder = config.notes_dir
        self.folder = git.root / config.notes_dir

    def all(self) -> list[Note]:
        """Every note folder, sorted by number, even if its note.md is missing."""
        if not self.folder.is_dir():
            return []
        notes = []
        for path in self.folder.iterdir():
            note_id = NoteId.parse(path.name)
            if note_id and path.is_dir():
                notes.append(Note(note_id, path, f"{self._git_folder}/{path.name}"))
        return sorted(notes, key=lambda note: note.id)

    def find(self, text: str) -> Note | None:
        return next((note for note in self.all() if note.id.text == text), None)

    def choose(self, text: str) -> Note:
        """Find the note that the user means with an ID or only its number."""
        note = self.find(text)
        if note is not None:
            return note
        numbered = [n for n in self.all() if text.isdecimal() and n.id.number == int(text)]
        if len(numbered) == 1:
            return numbered[0]
        if numbered:
            names = ", ".join(note.id.text for note in numbered)
            raise DevenotError(f"several notes have that number; choose one of {names}.")
        raise DevenotError(f"{text} does not exist; look for its folder in {self._git_folder}.")

    def all_active(self) -> list[Note]:
        """The notes that no commit contains yet.

        A folder without ``note.md`` is broken, not active: `devenot check` reports it.
        """
        candidates = [note for note in self.all() if note.path.is_file()]
        if not candidates:
            return []
        committed = set(self._git.files_in_head(self._git_folder))
        return [
            note
            for note in candidates
            if f"{note.id}/{NOTE_FILE}" not in committed
        ]

    def active(self) -> Note | None:
        """The active note, or an error if there is more than one."""
        notes = self.all_active()
        if len(notes) > 1:
            names = ", ".join(note.id.text for note in notes)
            raise DevenotError(
                f"there are several active notes ({names}); keep one and move "
                f"the others out of {self._git_folder}."
            )
        return notes[0] if notes else None

    def create(self, title: str) -> Note:
        active = self.active()
        if active:
            raise DevenotError(
                f"{active.id} is still active; commit it before starting another note."
            )
        number = max((note.id.number for note in self.all()), default=0) + 1
        note_id = NoteId.create(number, title)
        folder = self.folder / note_id.text
        folder.mkdir(parents=True)
        note = Note(note_id, folder, f"{self._git_folder}/{note_id}")
        with note.path.open("x", encoding="utf-8") as file:
            file.write(NoteDocument.template(title))
        return note


def _extension_of_source(source: Path) -> str:
    extension = drawing_extension(source.name)
    if extension is None:
        raise DevenotError(f"cannot use {source}; choose an .svg or .png file.")
    if not source.is_file():
        raise DevenotError(f"{source} is not a file; check the path given to --from.")
    return extension
