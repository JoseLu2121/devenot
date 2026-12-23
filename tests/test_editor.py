"""The editor's server, used like the page does."""

from __future__ import annotations

import http.client
import json
import threading
import time
from pathlib import Path

import pytest

from devenot.editor.server import TOKEN_HEADER, EditorServer
from devenot.editor.session import EditorSession
from devenot.excalidraw import empty_drawing
from devenot.git import Git
from devenot.project import Project

TWO_SHAPES = (
    Path(__file__).parent / "fixtures" / "two-shapes.excalidraw.svg"
).read_text()


class Page:
    def __init__(self, repo) -> None:
        self.repo = repo
        self.server = EditorServer(EditorSession(Project(Git(repo.root, repo.env))))
        self.server.seconds_to_come_back = 0.3
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()

    def request(self, method, path, body=None, headers=None):
        """Return the status, headers and body of an answer."""
        connection = http.client.HTTPConnection(self.server.origin, timeout=10)
        connection.request(
            method,
            path,
            None if body is None else json.dumps(body),
            {TOKEN_HEADER: self.server.token} | (headers or {}),
        )
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response.status, response.headers, data

    def api(self, method, path, body=None, status=200):
        actual, _, data = self.request(method, f"/api/{path}", body)
        assert actual == status, data
        return json.loads(data)


@pytest.fixture
def page(started):
    page = Page(started)
    yield page
    page.server.shutdown()
    page.thread.join(5)


@pytest.fixture
def note(page) -> dict:
    return page.api("POST", "note", {"title": "Qué pasó"})["note"]


def test_starts_without_a_note(page):
    assert page.api("GET", "state") == {"note": None}
    assert "title" in page.api("PUT", "note", {"text": "x"}, status=400)["error"]
    assert "a to z" in page.api("POST", "note", {"title": "?"}, status=400)["error"]


def test_continues_the_active_note(started):
    note = started.new_note("One")
    page = Page(started)
    assert page.api("GET", "state")["note"]["id"] == note
    page.server.shutdown()


def test_write_draw_and_commit(page, note):
    repo = page.repo
    assert note["id"] == "001-que-paso"
    name = page.api("POST", "drawings", {})["name"]
    assert name == "board-1.excalidraw.svg"
    assert page.api("POST", "drawings", {})["name"] == "board-2.excalidraw.svg"
    text = f"# Qué pasó\n\n## Problem\nÑandú\n\n![x]({name})\n"
    version = page.api("PUT", "note", {"text": text, "version": note["version"]})
    page.api("PUT", "note", {"text": text + "more\n", **version})

    _, headers, data = page.request("GET", f"/api/drawings/{name}")
    assert data.decode() == empty_drawing()
    save = {"svg": TWO_SHAPES, "version": headers["X-Version"]}
    page.api("PUT", f"drawings/{name}", save)

    repo.stage()
    repo.git("commit", "-qm", "x")
    folder = f"docs/notes/{note['id']}"
    assert repo.trailers() == [note["id"]]
    assert (repo.root / folder / "note.md").read_text("utf-8") == text + "more\n"
    assert (repo.root / folder / name).read_text() == TWO_SHAPES
    assert repo.status() == ""
    assert not list((repo.root / ".git").glob("devenot-save*"))
    assert page.api("GET", "state")["note"]["committed"]
    assert page.api("POST", "note", {"title": "Next"})["note"]["id"] == "002-next"


def test_never_overwrites_what_another_program_wrote(page, note):
    path = page.repo.write(f"docs/notes/{note['id']}/note.md", "from elsewhere")
    mine = {"text": "mine", "version": note["version"]}
    page.api("PUT", "note", mine, status=409)
    assert path.read_text() == "from elsewhere"
    page.api("PUT", "note", {"text": "mine", "version": None})
    assert path.read_text() == "mine"


def test_keeps_windows_line_endings(page, note):
    path = page.repo.root / f"docs/notes/{note['id']}/note.md"
    path.write_bytes(b"a\r\nb\r\n")
    state = page.api("GET", "state")["note"]
    assert state["text"] == "a\nb\n"
    page.api("PUT", "note", {"text": "a\nc\n", "version": state["version"]})
    assert path.read_bytes() == b"a\r\nc\r\n"


@pytest.mark.parametrize(
    "name", ["note.md", "..%2F..%2F..%2FREADME.md", "../note.md", "no.excalidraw.svg"]
)
def test_only_drawings_of_the_note(page, note, name):
    page.api("GET", f"drawings/{name}", status=400)
    body = {"svg": TWO_SHAPES, "version": None}
    page.api("PUT", f"drawings/{name}", body, status=400)


def test_a_board_without_scene_is_not_saved(page, note):
    name = page.api("POST", "drawings", {})["name"]
    body = {"svg": "<svg></svg>", "version": None}
    page.api("PUT", f"drawings/{name}", body, status=400)


def test_other_pages_are_refused(page, note):
    for headers in ({TOKEN_HEADER: "wrong"}, {"Host": "evil.example"}):
        status, _, data = page.request("GET", "/api/state", headers=headers)
        assert status == 403
        assert b"001" not in data


def test_the_bundle_is_in_the_package(page):
    status, headers, data = page.request("GET", "/")
    assert status == 200
    assert " 'unsafe-eval'" not in headers["Content-Security-Policy"]
    for name in (b"/editor.js", b"/editor.css", b"/icon.png"):
        assert name in data
        assert page.request("GET", name.decode())[0] == 200


@pytest.mark.parametrize("path", ["/../server.py", "/..%2Fserver.py", "//etc/passwd"])
def test_static_files_stay_in_their_folder(page, path):
    assert page.request("GET", path)[0] == 404


def test_ends_when_the_page_is_closed(page, note):
    connection = http.client.HTTPConnection(page.server.origin, timeout=10)
    headers = {TOKEN_HEADER: page.server.token}
    connection.request("GET", "/api/presence", headers=headers)
    response = connection.getresponse()
    assert json.loads(response.readline()) == {"committed": False}
    time.sleep(0.5)
    assert page.thread.is_alive()
    response.close()
    connection.close()
    page.thread.join(10)
    assert not page.thread.is_alive()


def test_new_needs_something_to_do(started):
    result = started.devenot("new")
    assert result.returncode == 1
    assert "--open" in result.stderr
