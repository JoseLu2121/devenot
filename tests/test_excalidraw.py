"""The fixtures were saved by the real extension, pomdtr.excalidraw-editor 3.9.0."""

from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree

import pytest

from devenot.excalidraw import element_ids, empty_drawing

FIXTURES = Path(__file__).parent / "fixtures"


def test_empty_drawing_is_a_valid_image_with_a_scene():
    drawing = empty_drawing()
    assert ElementTree.fromstring(drawing).tag == "{http://www.w3.org/2000/svg}svg"
    assert element_ids(drawing.encode()) == frozenset()


@pytest.mark.parametrize("extension", ["svg", "png"])
def test_reads_what_the_extension_saves(extension):
    data = (FIXTURES / f"two-shapes.excalidraw.{extension}").read_bytes()
    assert element_ids(data) == {"a", "b"}


@pytest.mark.parametrize("extension", ["svg", "png"])
def test_half_written_files(extension):
    data = (FIXTURES / f"two-shapes.excalidraw.{extension}").read_bytes()
    for size in range(0, len(data) // 2, 50):
        assert element_ids(data[:size]) is None


def test_other_images():
    assert element_ids(b"<svg></svg>") is None
