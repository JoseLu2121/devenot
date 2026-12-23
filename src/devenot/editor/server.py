"""A small web server that only this computer, and only this page, can use."""

from __future__ import annotations

import json
import secrets
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files as package_files
from socketserver import TCPServer
from urllib.parse import unquote

from ..errors import DevenotError
from .session import ConflictError, Document, EditorSession

TOKEN_HEADER = "X-Devenot-Token"

_HOST = "127.0.0.1"
_MAX_BODY = 200 * 1024 * 1024
_SECONDS_BETWEEN_PINGS = 1.0

_CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".woff2": "font/woff2",
}

# The page cannot contact any other server, whatever a note or a drawing contains.
_CONTENT_SECURITY_POLICY = (
    "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; "
    "script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self' data:; "
    "connect-src 'self' data: blob:; worker-src 'self' blob:"
)

# A worker follows the policy of its own script instead of the one of the page. The
# worker of Excalidraw, which makes fonts smaller, needs `eval`; the page does not.
_WORKER_SECURITY_POLICY = _CONTENT_SECURITY_POLICY.replace(
    "'wasm-unsafe-eval'", "'unsafe-eval'"
)


class Visitors:
    """Knows whether the page is still open in some tab."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._open_pages = 0
        self._left_at: float | None = None
        self._waiting_since = time.monotonic()

    def __enter__(self) -> None:
        with self._lock:
            self._open_pages += 1

    def __exit__(self, *_: object) -> None:
        with self._lock:
            self._open_pages -= 1
            self._left_at = time.monotonic()

    def are_gone(self, *, seconds_to_arrive: float, seconds_to_come_back: float) -> bool:
        """Did nobody come, or did the last page close long enough ago?"""
        with self._lock:
            if self._open_pages:
                return False
            if self._left_at is None:
                return time.monotonic() - self._waiting_since >= seconds_to_arrive
            return time.monotonic() - self._left_at >= seconds_to_come_back


class EditorServer(ThreadingHTTPServer):
    daemon_threads = True

    #: Enough to open the address by hand if the browser did not start.
    seconds_to_arrive = 600.0
    #: Enough to reload the page without stopping the server.
    seconds_to_come_back = 5.0

    def __init__(self, session: EditorSession) -> None:
        super().__init__((_HOST, 0), _Handler)
        self.session = session
        self.visitors = Visitors()
        self.token = secrets.token_urlsafe(24)
        self.origin = f"{_HOST}:{self.server_address[1]}"

    def server_bind(self) -> None:
        # HTTPServer also looks up the name of the computer, which can be slow.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    @property
    def url(self) -> str:
        # Browsers do not send what follows "#", so the token stays in the page.
        return f"http://{self.origin}/#{self.token}"

    def run(self) -> None:
        """Serve until the page is closed or the user presses Ctrl+C."""
        threading.Thread(target=self._stop_when_alone, daemon=True).start()
        try:
            self.serve_forever(poll_interval=0.1)
        except KeyboardInterrupt:
            pass
        finally:
            self.server_close()

    def _stop_when_alone(self) -> None:
        while not self.visitors.are_gone(
            seconds_to_arrive=self.seconds_to_arrive,
            seconds_to_come_back=self.seconds_to_come_back,
        ):
            time.sleep(0.2)
        self.shutdown()


class _Handler(BaseHTTPRequestHandler):
    server: EditorServer
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        self._handle()

    def do_POST(self) -> None:
        self._handle()

    def do_PUT(self) -> None:
        self._handle()

    def do_DELETE(self) -> None:
        self._handle()

    def log_message(self, format: str, *args: object) -> None:
        """Keep the terminal quiet."""

    def _handle(self) -> None:
        path = self.path.partition("?")[0]
        # Another website could point its own name to this address.
        if self.headers.get("Host") != self.server.origin:
            self._refuse("wrong host")
        elif not path.startswith("/api/"):
            self._send_static(path)
        elif not secrets.compare_digest(
            self.headers.get(TOKEN_HEADER, "").encode(), self.server.token.encode()
        ):
            self._refuse("open the editor again with `devenot open`.")
        else:
            self._run_api(path.removeprefix("/api/"))

    def _run_api(self, path: str) -> None:
        try:
            body = self._read_body()
            session = self.server.session
            route = [unquote(part) for part in path.split("/")]
            match self.command, *route:
                case "GET", "ping":
                    self._send_json({})
                case "POST", "notes":
                    note_id = session.create_note(_text(body, "title"))
                    self._send_json(session.read_note(note_id))
                case "GET", "notes", note_id:
                    self._send_json(session.read_note(note_id))
                case "PUT", "notes", note_id:
                    version = session.save_text(
                        note_id, _text(body, "text"), body.get("version")
                    )
                    self._send_json({"version": version})
                case "GET", "notes", note_id, "presence":
                    self._follow_presence(note_id)
                case "POST", "notes", note_id, "drawings":
                    self._send_json({"name": session.create_canvas(note_id)})
                case "GET", "notes", note_id, "drawings", name:
                    self._send_drawing(session.read_drawing(note_id, name), name)
                case "PUT", "notes", note_id, "drawings", name:
                    version = session.save_canvas(
                        note_id, name, _text(body, "svg"), body.get("version")
                    )
                    self._send_json({"version": version})
                case "DELETE", "notes", note_id, "drawings", name:
                    session.remove_drawing(note_id, name)
                    self._send_json({})
                case "POST", "notes", note_id, "drawings", name, "restore":
                    session.restore_drawing(note_id, name)
                    self._send_json({})
                case "GET", "presence":
                    self._follow_presence(None)
                case _:
                    self._send_error(HTTPStatus.NOT_FOUND, "not found")
        except ConflictError as error:
            self._send_error(HTTPStatus.CONFLICT, str(error))
        except DevenotError as error:
            self._send_error(HTTPStatus.BAD_REQUEST, str(error))
        except ConnectionError:
            self.close_connection = True  # The page was closed.
        except OSError as error:
            self._send_error(HTTPStatus.INTERNAL_SERVER_ERROR, str(error))

    def _read_body(self) -> dict[str, object]:
        length = int(self.headers.get("Content-Length") or 0)
        if length > _MAX_BODY:
            self.close_connection = True
            raise DevenotError("this file is too big.")
        if not length:
            return {}
        try:
            body = json.loads(self.rfile.read(length))
        except ValueError as error:
            raise DevenotError("the request is not valid JSON.") from error
        if not isinstance(body, dict):
            raise DevenotError("the request is not a JSON object.")
        return body

    def _follow_presence(self, note_id: str | None) -> None:
        """Keep an answer open for as long as the page is.

        The page that asks for a title has no note yet.
        """
        self.close_connection = True
        session = self.server.session
        with self.server.visitors:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            while True:
                committed = note_id is not None and session.is_committed(note_id)
                status = {"committed": committed}
                self.wfile.write(json.dumps(status).encode() + b"\n")
                time.sleep(_SECONDS_BETWEEN_PINGS)

    def _send_drawing(self, document: Document, name: str) -> None:
        content_type = _CONTENT_TYPES[name[name.rindex(".") :].lower()]
        self._send(document.data, content_type, {"X-Version": document.version})

    def _send_static(self, path: str) -> None:
        name = path.removeprefix("/") or "index.html"
        parts = name.split("/")
        file = package_files(__package__).joinpath("static", *parts)
        content_type = _CONTENT_TYPES.get("." + name.rpartition(".")[2])
        is_safe = all(part and part != ".." and "\\" not in part for part in parts)
        if self.command != "GET" or not is_safe or not content_type or not file.is_file():
            self._send_error(HTTPStatus.NOT_FOUND, "not found")
            return
        self._send(file.read_bytes(), content_type)

    def _refuse(self, message: str) -> None:
        self.close_connection = True
        self._send_error(HTTPStatus.FORBIDDEN, message)

    def _send_json(self, value: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(json.dumps(value).encode(), "application/json", status=status)

    def _send_error(self, status: HTTPStatus, message: str) -> None:
        self._send_json({"error": message}, status)

    def _send(
        self,
        data: bytes,
        content_type: str,
        headers: dict[str, str] | None = None,
        status: HTTPStatus = HTTPStatus.OK,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        is_script = content_type == _CONTENT_TYPES[".js"]
        policy = _WORKER_SECURITY_POLICY if is_script else _CONTENT_SECURITY_POLICY
        self.send_header("Content-Security-Policy", policy)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)


def _text(body: dict[str, object], key: str) -> str:
    value = body.get(key)
    if not isinstance(value, str):
        raise DevenotError(f"`{key}` must be some text.")
    return value
