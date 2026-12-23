"""The scene that Excalidraw embeds inside its SVG and PNG files."""

from __future__ import annotations

import base64
import json
import re
import struct
import zlib
from collections.abc import Iterator

_SCENE_TYPE = "application/vnd.excalidraw+json"

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_VERSION = re.compile(rb"<!-- payload-version:(\d+) -->")
_PAYLOAD = re.compile(rb"<!-- payload-start -->\s*(.+?)\s*<!-- payload-end -->", re.S)

_EMPTY_SCENE = {
    "type": "excalidraw",
    "version": 2,
    "source": "devenot",
    "elements": [],
    "appState": {"viewBackgroundColor": "#ffffff"},
    "files": {},
}

_SVG = """\
<svg version="1.1" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200" \
width="320" height="200">
  <!-- svg-source:excalidraw -->
  <!-- payload-type:{type} --><!-- payload-version:2 -->\
<!-- payload-start -->{payload}<!-- payload-end -->
  <rect x="0" y="0" width="320" height="200" fill="#ffffff"></rect>
</svg>
"""


def empty_drawing() -> str:
    """Build an SVG that is a valid image and opens as an empty scene.

    The editor also accepts an empty file, but GitHub shows it as a broken image.
    """
    scene = json.dumps(_EMPTY_SCENE, separators=(",", ":"))
    payload = base64.b64encode(scene.encode("ascii")).decode("ascii")
    return _SVG.format(type=_SCENE_TYPE, payload=payload)


def element_ids(data: bytes) -> frozenset[str] | None:
    """List the elements of a drawing, or ``None`` if its scene cannot be read."""
    try:
        text = _png_scene(data) if data.startswith(_PNG_SIGNATURE) else _svg_scene(data)
        scene = json.loads(text)
        if "encoded" in scene:
            scene = json.loads(_decode(scene))
        return frozenset(
            element["id"]
            for element in scene["elements"]
            if not element.get("isDeleted")
        )
    except (ValueError, KeyError, TypeError, AttributeError, struct.error, zlib.error):
        return None  # Not an Excalidraw file, or one that is only half written.


def _svg_scene(data: bytes) -> str:
    payload = _PAYLOAD.search(data)
    if payload is None:
        raise ValueError("no scene")
    version = _VERSION.search(data)
    # Version 1 wrote UTF-8. Since version 2, each byte is one character.
    is_first = version is None or version[1] == b"1"
    return base64.b64decode(payload[1]).decode("utf-8" if is_first else "latin-1")


def _png_scene(data: bytes) -> str:
    for kind, content in _png_chunks(data):
        keyword, _, text = content.partition(b"\0")
        if kind == b"tEXt" and keyword == _SCENE_TYPE.encode("ascii"):
            return text.decode("latin-1")
    raise ValueError("no scene")


def _png_chunks(data: bytes) -> Iterator[tuple[bytes, bytes]]:
    position = len(_PNG_SIGNATURE)
    while position < len(data):
        length, kind = struct.unpack_from(">I4s", data, position)
        start = position + 8
        yield kind, data[start : start + length]
        position = start + length + 4  # The checksum


def _decode(scene: dict[str, str]) -> str:
    content = scene["encoded"].encode("latin-1")
    if scene.get("compressed"):
        content = zlib.decompress(content)
    return content.decode("utf-8")
