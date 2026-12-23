"""Images and links that go from a note to other files of the repository."""

from __future__ import annotations

import shutil
from pathlib import Path
from urllib.parse import quote

from ..document import local_path
from ..notes import NOTE_FILE, Note
from .github import GitHubRepository

#: The way from the page of a note, `notes/<ID>/index.html`, to the top.
TOP_FROM_NOTE = "../../"

_IMAGE_SUFFIXES = {".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif"}


class SiteFiles:
    """Copies the images that the notes use, and only those."""

    def __init__(
        self, root: Path, output: Path, github: GitHubRepository | None
    ) -> None:
        self._root = root.resolve()
        self._output = output
        self._github = github

    def image_url(self, note: Note, target: str) -> str:
        """Copy a local image and return its URL. Leave the others as they are."""
        path = self._find(note, target)
        if path is None or path.suffix.lower() not in _IMAGE_SUFFIXES:
            return target
        relative = Path("files") / path.relative_to(self._root)
        copy = self._output / relative
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, copy)
        return TOP_FROM_NOTE + quote(relative.as_posix())

    def link_url(self, note: Note, target: str) -> str:
        """Lead to the page of another note, or to the file in GitHub."""
        path = self._find(note, target)
        if path is None:
            return target
        if path.name == NOTE_FILE and path.parent.parent == note.folder.parent.resolve():
            return f"../{path.parent.name}/index.html"
        if self._github is None:
            return target
        return self._github.file_url(path.relative_to(self._root).as_posix())

    def _find(self, note: Note, target: str) -> Path | None:
        """Resolve a link, ignoring anything outside of the repository."""
        local = local_path(target)
        if not local or "\0" in local:
            return None
        base = self._root if local.startswith("/") else note.folder
        path = (base / local.lstrip("/")).resolve()
        if not path.is_file() or not path.is_relative_to(self._root):
            return None
        return path
