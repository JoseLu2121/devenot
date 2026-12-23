"""Turning a note into HTML."""

from __future__ import annotations

from ..errors import DevenotError
from ..notes import Note
from .files import SiteFiles

try:
    from markdown_it import MarkdownIt
except ImportError as error:
    raise DevenotError(
        "`devenot build` needs one more package; run "
        "`pipx inject devenot markdown-it-py`."
    ) from error


class NoteRenderer:
    def __init__(self, files: SiteFiles) -> None:
        self._files = files
        # Without `html`, tags inside a note are shown as text. The parser also
        # rejects dangerous links, such as `javascript:`.
        self._markdown = MarkdownIt("commonmark", {"html": False}).enable(
            ["table", "strikethrough"]
        )

    def render(self, note: Note) -> str:
        tokens = self._markdown.parse(note.document.without_comments())
        for token in tokens:
            for child in token.children or []:
                if child.type == "image":
                    source = str(child.attrs["src"])
                    child.attrs["src"] = self._files.image_url(note, source)
                elif child.type == "link_open":
                    target = str(child.attrs["href"])
                    child.attrs["href"] = self._files.link_url(note, target)
        return self._markdown.renderer.render(tokens, self._markdown.options, {})
