"""The HTML of each page. Everything that is not markup is escaped here."""

from __future__ import annotations

from collections.abc import Sequence
from html import escape

from ..history import Commit
from ..notes import Note
from ..recording.summary import ProcessSummary
from .files import TOP_FROM_NOTE
from .github import GitHubRepository
from .replay import Frame, frames_to_json
from .timeline import Timeline

_PAGE = """\
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="{top}style.css">
</head>
<body>
<main>
{body}
</main>
</body>
</html>
"""

_REPLAY = """\
<section id="replay" hidden>
<h2>Timelapse</h2>
<div class="controls">
<button type="button">Play</button>
<input type="range" min="0" value="0" aria-label="Moment">
<output></output>
</div>
<div class="stage"></div>
<script type="application/json">{frames}</script>
<script src="{top}replay.js"></script>
</section>"""


class Pages:
    def __init__(
        self, title: str, timeline: Timeline, github: GitHubRepository | None
    ) -> None:
        self._title = title
        self._timeline = timeline
        self._github = github

    def index(self) -> str:
        commits = self._timeline.commits
        items = "\n".join(self._timeline_item(commit) for commit in commits)
        linked = sum(bool(self._timeline.notes_of(commit)) for commit in commits)
        body = (
            f"<header><h1>{escape(self._title)}</h1>\n"
            f"<p>{_count(len(commits), 'commit')}, {linked} with a note</p></header>\n"
            f'<ol class="timeline">\n{items}\n</ol>'
        )
        return _page(self._title, "", body)

    def note(
        self,
        note: Note,
        content: str,
        extra_drawings: Sequence[tuple[str, str]],
        summary: ProcessSummary | None,
        frames: Sequence[Frame],
    ) -> str:
        """Build the page of a note. ``content`` is already HTML."""
        parts = [
            f'<nav><a href="{TOP_FROM_NOTE}index.html">{escape(self._title)}</a></nav>',
            f"<article>\n{content}</article>",
        ]
        if extra_drawings:
            images = "\n".join(
                f'<img src="{escape(url)}" alt="{escape(name)}">'
                for name, url in extra_drawings
            )
            parts.append(f"<section>\n<h2>More drawings</h2>\n{images}\n</section>")
        parts.append(self._commits_of(note))
        if summary is not None:
            parts.append(_process(summary))
        if frames:
            parts.append(
                _REPLAY.format(frames=frames_to_json(frames), top=TOP_FROM_NOTE)
            )
        return _page(
            f"{_title_of(note)} · {self._title}", TOP_FROM_NOTE, "\n".join(parts)
        )

    def _timeline_item(self, commit: Commit) -> str:
        notes = self._timeline.notes_of(commit)
        links = "".join(
            f'\n<a class="note" href="notes/{note.id}/index.html">'
            f"{escape(_title_of(note))}</a>"
            for note in notes
        )
        css_class = ' class="linked"' if notes else ""
        return f"<li{css_class}>{self._commit(commit)}{links}</li>"

    def _commits_of(self, note: Note) -> str:
        commits = self._timeline.commits_of(note)
        if not commits:
            return "<section>\n<h2>Commits</h2>\n<p>Not committed yet.</p>\n</section>"
        items = "\n".join(f"<li>{self._commit(commit)}</li>" for commit in commits)
        return f"<section>\n<h2>Commits</h2>\n<ul>\n{items}\n</ul>\n</section>"

    def _commit(self, commit: Commit) -> str:
        name = f"<code>{commit.short_hash}</code>"
        if self._github is not None:
            url = escape(self._github.commit_url(commit.hash))
            name = f'<a href="{url}">{name}</a>'
        return (
            f'<span class="subject">{escape(commit.subject)}</span>\n'
            f'<span class="details">{name} · {escape(commit.author)} · '
            f'<time datetime="{escape(commit.date)}">{escape(commit.date[:10])}</time>'
            "</span>"
        )


def _process(summary: ProcessSummary) -> str:
    facts = "\n".join(
        f"<div><dt>{escape(name)}</dt><dd>{escape(value)}</dd></div>"
        for name, value in summary.facts()
    )
    return (
        "<section>\n<h2>How it was written</h2>\n"
        "<p>From the log that the author chose to record. It is evidence, not proof: "
        f"it counts saved files and could be edited.</p>\n<dl>\n{facts}\n</dl>\n"
        "</section>"
    )


def _title_of(note: Note) -> str:
    return note.document.title or note.id.text


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _page(title: str, top: str, body: str) -> str:
    return _PAGE.format(title=escape(title), top=top, body=body)
