"""Writing the website to a folder."""

from __future__ import annotations

import shutil
from importlib.resources import files as package_files
from pathlib import Path

from ..errors import DevenotError
from ..history import History
from ..notes import Note
from ..project import Project
from ..recording.log import ProcessLog
from ..recording.summary import ProcessSummary
from .files import SiteFiles
from .github import GitHubRepository
from .markdown import NoteRenderer
from .pages import Pages
from .replay import read_frames
from .timeline import Timeline

#: Keeps the website out of Git, and shows that devenot created the folder.
_MARKER_NAME = ".gitignore"
_MARKER = "# Created by `devenot build`, which replaces this whole folder.\n*\n"

_ASSETS = ("style.css", "replay.js")


class SiteBuilder:
    def __init__(self, project: Project, output: Path) -> None:
        github = GitHubRepository.from_remote(
            project.git.remote_url("origin"), project.config.branch
        )
        self._output = output
        self._notes = [note for note in project.notes.all() if note.path.is_file()]
        self._timeline = Timeline(History(project.git), self._notes)
        self._files = SiteFiles(project.root, output, github)
        self._renderer = NoteRenderer(self._files)
        self._pages = Pages(project.config.title, self._timeline, github)

    def build(self) -> None:
        self._prepare_folder()
        assets = package_files(__package__) / "assets"
        for name in _ASSETS:
            self._write(name, (assets / name).read_text(encoding="utf-8"))
        self._write("index.html", self._pages.index())
        for note in self._notes:
            self._write(f"notes/{note.id}/index.html", self._note_page(note))

    def _prepare_folder(self) -> None:
        """Empty the folder, but only if devenot created it."""
        marker = self._output / _MARKER_NAME
        if self._output.is_dir() and any(self._output.iterdir()):
            if not marker.is_file() or marker.read_text("utf-8") != _MARKER:
                raise DevenotError(
                    f"{self._output} has files that devenot did not create; choose "
                    "another folder with --output."
                )
            shutil.rmtree(self._output)
        self._output.mkdir(parents=True, exist_ok=True)
        marker.write_text(_MARKER, encoding="utf-8")

    def _note_page(self, note: Note) -> str:
        events = ProcessLog(note.folder).events()
        shown = {Path(image).name for image in note.document.local_images}
        extra_drawings = [
            (drawing.name, self._files.image_url(note, drawing.name))
            for drawing in note.drawings
            if drawing.name not in shown
        ]
        return self._pages.note(
            note,
            content=self._renderer.render(note),
            extra_drawings=extra_drawings,
            summary=ProcessSummary.of(events) if events else None,
            frames=read_frames(note, events, self._files),
        )

    def _write(self, name: str, text: str) -> None:
        path = self._output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
