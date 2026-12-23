"""The scene that Excalidraw embeds inside its SVG files."""

from __future__ import annotations

import base64
import json

_SCENE_TYPE = "application/vnd.excalidraw+json"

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
