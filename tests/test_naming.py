from __future__ import annotations

import pytest

from devenot.errors import DevenotError
from devenot.naming import MAX_SLUG_LENGTH, NoteId, slugify


@pytest.mark.parametrize(
    ("text", "slug"),
    [
        ("Slice lost its gradient", "slice-lost-its-gradient"),
        ("  ¿Qué pasó, Ñandú?  ", "que-paso-nandu"),
        ("a/../b", "a-b"),
        ("a" * 49 + " word", "a" * 49),
    ],
)
def test_slugify(text, slug):
    assert slugify(text) == slug
    assert len(slug) <= MAX_SLUG_LENGTH


@pytest.mark.parametrize("text", ["", "???", "日本"])
def test_empty_slug_is_an_error(text):
    with pytest.raises(DevenotError):
        slugify(text)


def test_note_id():
    assert str(NoteId.create(7, "Hi there")) == "007-hi-there"
    assert str(NoteId.create(1234, "x")) == "1234-x"
    assert NoteId.parse("0012-a-b").number == 12


@pytest.mark.parametrize("text", ["01-a", "001", "001-", "001-A", "001-a/..", "001-a\n"])
def test_not_a_note_id(text):
    assert NoteId.parse(text) is None
