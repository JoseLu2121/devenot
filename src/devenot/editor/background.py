"""Running the editor without keeping the terminal busy."""

from __future__ import annotations

import http.client
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from ..errors import DevenotError
from ..notes import Note
from ..project import Project
from .server import TOKEN_HEADER, EditorServer
from .session import EditorSession

SERVE_COMMAND = "serve-editor"


class BackgroundEditor:
    """The editor of one repository, in a process that ends with its page.

    Its address is in a file of the Git directory that only the user can read, so
    that a second `devenot open` finds the same editor.
    """

    def __init__(self, project: Project) -> None:
        self._project = project
        self._address_file = project.git.git_path("devenot-editor")

    def start(self, note: Note | None) -> str:
        """Return the address where ``note`` is open, or the one that starts a note."""
        url = self._running_url() or self._launch()
        return f"{url}/{note.id}" if note else url

    def serve(self) -> None:
        """Be the background process. ``_launch`` reads the address from stdout."""
        server = EditorServer(EditorSession(self._project))
        self._remember(server.url)
        print(server.url, flush=True)
        _forget_terminal()
        try:
            server.run()
        finally:
            if self._read_address() == server.url:
                self._address_file.unlink(missing_ok=True)

    def _launch(self) -> str:
        process = subprocess.Popen(
            [sys.executable, "-m", "devenot", SERVE_COMMAND],
            cwd=self._project.root,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,  # Closing the terminal does not stop it.
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert process.stdout is not None and process.stderr is not None
        with process.stdout, process.stderr:
            url = process.stdout.readline().strip()
            if not url:
                detail = process.stderr.read().strip().removeprefix("devenot: ")
                raise DevenotError(detail or "the editor could not start.")
        # The process has to outlive this one, so do not warn about it.
        process.returncode = 0
        return url

    def _running_url(self) -> str | None:
        url = self._read_address()
        if not url:
            return None
        address = urlsplit(url)
        connection = http.client.HTTPConnection(address.netloc, timeout=2)
        try:
            headers = {TOKEN_HEADER: address.fragment}
            connection.request("GET", "/api/ping", headers=headers)
            return url if connection.getresponse().status == 200 else None
        except (OSError, http.client.HTTPException):
            return None  # It ended without cleaning up, or it is another program.
        finally:
            connection.close()

    def _read_address(self) -> str:
        try:
            return self._address_file.read_text(encoding="utf-8")
        except FileNotFoundError:
            return ""

    def _remember(self, url: str) -> None:
        self._address_file.unlink(missing_ok=True)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        descriptor = os.open(self._address_file, flags, 0o600)
        with open(descriptor, "w", encoding="utf-8") as file:
            file.write(url)


def _forget_terminal() -> None:
    """Whoever started this process will not read its output any more."""
    with Path(os.devnull).open("w") as nowhere:
        for stream in (sys.stdout, sys.stderr):
            os.dup2(nowhere.fileno(), stream.fileno())
