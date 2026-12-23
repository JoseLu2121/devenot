"""The frames of the timelapse, if the note was recorded with `--replay`."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass

from ..notes import NOTE_FILE, Note, drawing_extension
from ..recording.log import ProcessEvent
from ..recording.recorder import COPIES_FOLDER
from .files import SiteFiles


@dataclass(frozen=True)
class Frame:
    session: int
    t: int
    file: str
    #: The text of the note, or the URL of a drawing. Both are missing if deleted.
    text: str | None = None
    src: str | None = None


def read_frames(
    note: Note, events: Sequence[ProcessEvent], files: SiteFiles
) -> list[Frame]:
    if not any(event.copy for event in events):
        return []
    frames = []
    for event in events:
        if event.copy is None:
            if event.size == 0:  # Deleted
                frames.append(Frame(event.session, event.t, event.file))
            continue
        # The log is a file that anyone can edit, so do not trust its paths.
        folder, _, name = event.copy.partition("/")
        path = note.folder / COPIES_FOLDER / name
        is_plain = folder == COPIES_FOLDER and "/" not in name and "\\" not in name
        if not is_plain or path.is_symlink() or not path.is_file():
            continue
        if event.file == NOTE_FILE:
            text = path.read_text(encoding="utf-8", errors="replace")
            frames.append(Frame(event.session, event.t, event.file, text=text))
        elif drawing_extension(name):
            src = files.image_url(note, f"{COPIES_FOLDER}/{name}")
            frames.append(Frame(event.session, event.t, event.file, src=src))
    return frames


def frames_to_json(frames: Sequence[Frame]) -> str:
    """Write JSON that is safe inside a ``<script>`` element."""
    text = json.dumps([frame.__dict__ for frame in frames], ensure_ascii=False)
    return text.replace("<", "\\u003c")
