"""What devenot understands of the Markdown inside ``note.md``."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property
from urllib.parse import unquote

_TEMPLATE = """\
# {title}

## Problem
<!-- What was going wrong? Two sentences anyone could follow. -->

## Cause
<!-- Why did it happen? -->

## Fix and proof
<!-- What changed, and which test or number shows it works? -->

## What I learned
<!-- Include what you believed at first that turned out to be false. -->
"""

_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")
_HEADING = re.compile(r" {0,3}(#{1,6})(?:\s+(.*?))?(?:\s+#+)?\s*")
_INLINE_CODE = re.compile(r"(`+).+?\1")
_CODE_OR_COMMENT = re.compile(r"(`+).+?\1|<!--")
_IMAGE = re.compile(
    r"!\[(?:\\.|[^\]\\])*\]"  # ![alt]
    r"\(\s*(?:<(?P<quoted>[^<>]*)>"  # (<some path>
    r"|(?P<plain>(?:\\.|[^\s()\\]|\([^\s()]*\))+))"  # (path
    r"(?:\s+[\"'(].*?)?\s*\)"  # "title")
)
_IMAGE_TAG = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_IMAGE_TAG_SOURCE = re.compile(r"\bsrc\s*=\s*[\"']([^\"']+)[\"']", re.IGNORECASE)
_REMOTE = re.compile(r"[a-z][a-z0-9+.-]+:|//|#", re.IGNORECASE)


@dataclass(frozen=True)
class Line:
    """A line of the note without its comments."""

    text: str
    is_code: bool = False

    @cached_property
    def heading(self) -> tuple[int, str] | None:
        """The level and text, if this line is a heading."""
        match = None if self.is_code else _HEADING.fullmatch(self.text)
        return (len(match[1]), match[2] or "") if match else None

    @cached_property
    def has_words(self) -> bool:
        """Is there something written, other than headings and images?"""
        if self.heading:
            return False
        text = self.text
        if not self.is_code:
            text = _IMAGE_TAG.sub("", _IMAGE.sub("", text))
        return re.search(r"\w", text) is not None


@dataclass(frozen=True)
class NoteDocument:
    """The text of a note, as written by a person."""

    text: str

    @staticmethod
    def template(title: str) -> str:
        return _TEMPLATE.format(title=" ".join(title.split()))

    @cached_property
    def lines(self) -> list[Line]:
        return list(_visible_lines(self.text))

    @property
    def title(self) -> str | None:
        return next((line.heading[1] for line in self.lines if line.heading), None)

    @property
    def is_blank(self) -> bool:
        """Has nobody written anything yet?"""
        return not any(line.has_words for line in self.lines)

    @property
    def empty_sections(self) -> list[str]:
        """The level 2 headings that have no text below."""
        written: dict[str, bool] = {}
        section = None
        for line in self.lines:
            if line.heading and line.heading[0] <= 2:
                section = line.heading[1] if line.heading[0] == 2 else None
                if section is not None:
                    written.setdefault(section, False)
            elif section is not None and line.has_words:
                written[section] = True
        return [name for name, has_words in written.items() if not has_words]

    @property
    def local_images(self) -> list[str]:
        """The paths of the images that should be in the repository."""
        targets = []
        for line in self.lines:
            if line.is_code:
                continue
            text = _INLINE_CODE.sub("", line.text)
            for match in _IMAGE.finditer(text):
                raw = match["quoted"] if match["plain"] is None else match["plain"]
                targets.append(re.sub(r"\\([^\w\s])", r"\1", raw))
            for tag in _IMAGE_TAG.findall(text):
                targets += _IMAGE_TAG_SOURCE.findall(tag)
        paths = (local_path(target) for target in targets)
        return [path for path in paths if path is not None]

    def without_comments(self) -> str:
        return "\n".join(line.text for line in self.lines) + "\n"


def local_path(target: str) -> str | None:
    """Turn a link target into a path, or ``None`` if it is not a local file."""
    if not target or _REMOTE.match(target):
        return None
    return unquote(re.split(r"[?#]", target, maxsplit=1)[0])


def _visible_lines(text: str) -> Iterator[Line]:
    fence = ""  # The marker that opened the current code block.
    in_comment = False
    for raw in text.splitlines():
        if fence:
            yield Line(raw, is_code=True)
            marker = _FENCE.match(raw)
            if marker and marker[1].startswith(fence) and not raw[marker.end() :].strip():
                fence = ""
            continue
        visible, in_comment = _strip_comments(raw, in_comment)
        marker = _FENCE.match(visible)
        if marker:
            fence = marker[1]
        yield Line(visible, is_code=bool(marker))


def _strip_comments(line: str, in_comment: bool) -> tuple[str, bool]:
    """Return the visible part, and whether a comment continues on the next line."""
    visible = ""
    position = 0
    while True:
        if in_comment:
            end = line.find("-->", position)
            if end < 0:
                return visible, True
            position, in_comment = end + 3, False
        match = _CODE_OR_COMMENT.search(line, position)
        if match is None:
            return visible + line[position:], False
        if match[1]:  # Inline code may mention a comment without being one.
            visible += line[position : match.end()]
            position = match.end()
        else:
            visible += line[position : match.start()]
            position, in_comment = match.end(), True
