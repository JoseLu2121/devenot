"""Rules for note IDs (``NNN-slug``) and drawing names."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .errors import DevenotError

MAX_SLUG_LENGTH = 50

_NOTE_ID = re.compile(r"(?P<number>[0-9]{3,})-(?P<slug>[a-z0-9]+(?:-[a-z0-9]+)*)")


def slugify(text: str) -> str:
    """Turn any text into lowercase ASCII words joined by hyphens."""
    decomposed = unicodedata.normalize("NFKD", text)
    ascii_text = decomposed.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    slug = slug[:MAX_SLUG_LENGTH].rstrip("-")
    if not slug:
        raise DevenotError(
            f"cannot make a file name from {text!r}; use some letters from a to z."
        )
    return slug


@dataclass(frozen=True, order=True)
class NoteId:
    """The number and slug that name a note's folder."""

    number: int
    slug: str
    #: The folder name as written, because ``001`` and ``0001`` are both number 1.
    text: str

    @classmethod
    def parse(cls, text: str) -> NoteId | None:
        match = _NOTE_ID.fullmatch(text)
        return cls(int(match["number"]), match["slug"], text) if match else None

    @classmethod
    def create(cls, number: int, title: str) -> NoteId:
        slug = slugify(title)
        return cls(number, slug, f"{number:03d}-{slug}")

    def __str__(self) -> str:
        return self.text
