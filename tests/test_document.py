from __future__ import annotations

import pytest

from devenot.document import NoteDocument

SECTIONS = ["Problem", "Cause", "Fix and proof", "What I learned"]


def test_template_is_blank():
    note = NoteDocument(NoteDocument.template("A\n title"))
    assert note.title == "A title"
    assert note.is_blank
    assert note.empty_sections == SECTIONS


@pytest.mark.parametrize(
    "text",
    [
        "## A\n![words](x.png)\n",
        "## A\n### B\n- \n---\n",
        "## A\n<!-- two\nlines -->\n",
        '## A\n<img src="a.png" alt="words">',
        "## A\n<!-- never closed\nwords",
    ],
)
def test_still_blank(text):
    assert NoteDocument(text).is_blank


@pytest.mark.parametrize(
    "text",
    [
        "Written without sections",
        "## A\n```\n# only code\n```\n",
        "## A\nUse `<!--` to open one",
        "## A\n<!-- hint --> answer",
    ],
)
def test_not_blank(text):
    assert not NoteDocument(text).is_blank


def test_empty_sections():
    text = "# T\n## A\nyes\n## B\n## C\n### sub\ntext\n## D\n```\n## not a section\n```\n"
    assert NoteDocument(text).empty_sections == ["B"]


def test_local_images():
    text = r"""
![a](one.svg) ![b](<two words.png> "title") ![\]](sub/th%20ree.png#x)
![p](four(1).png) <img width=3 src="five.png">
![remote](https://example.com/x.png) ![data](data:image/png;base64,AA)
`![code](no.png)` <!-- ![comment](no.png) -->
```
![fence](no.png)
```
"""
    assert NoteDocument(text).local_images == [
        "one.svg", "two words.png", "sub/th ree.png", "four(1).png", "five.png",
    ]  # fmt: skip
