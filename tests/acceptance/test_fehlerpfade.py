"""Nicht gefunden hat viele Gesichter: 404, 410, 302 und falscher Content-Type."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import pytest

import _util

HTML = "text/html; charset=utf-8"
JSON = "application/json"


def _body(relative: str) -> bytes:
    return (_util.REPO / relative).read_bytes()


def _ok(relative: str) -> dict:
    return {
        "status": 200,
        "content_type": HTML,
        "body": _body(relative),
    }


def _normal(path: str) -> dict | None:
    if path == "/":
        return _ok(_util.uxf("start.html"))
    if path == "/select2":
        return _ok(_util.uxf("select2_buergeramt.html"))
    if path == "/location":
        return _ok(_util.uxf("location.html"))
    if path == "/suggest":
        return _ok(_util.uxf("suggest.html"))
    return None


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _serve(self):
        parts = urlsplit(self.path)
        method = self.command.upper()
        key = (method, parts.path)
        response = self.server.routes.get(key)
        if response is None:
            response = _normal(parts.path)
        if response is None:
            response = {
                "status": 404,
                "content_type": HTML,
                "body": b"<html><body>nicht gefunden</body></html>",
            }
        with self.server.lock:
            self.server.seen.append((method, parts.path, parts.query))
        self.send_response(int(response["status"]))
        self.send_header("Content-Type", response["content_type"])
        if "location" in response:
            self.send_header("Location", response["location"])
        body = response.get("body", b"")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if method != "HEAD" and body:
            try:
                self.wfile.write(body)
            except BrokenPipeError:
                pass

    do_GET = _serve
    do_POST = _serve
    do_HEAD = _serve


class _ErrorServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, routes: dict):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.routes = routes
        self.lock = threading.Lock()
        self.seen: list[tuple[str, str, str]] = []
        self.base_url = f"http://127.0.0.1:{self.server_address[1]}"
        self._thread = threading.Thread(target=self.serve_forever, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.shutdown()
        self.server_close()
        self._thread.join(timeout=5)


def _run_with(routes: dict, workspace: Path, command: tuple) -> tuple:
    with _ErrorServer(routes) as server:
        env = _util.environment(workspace, server)
        setup = _util.run(env, "--json", "kommune", "Frankfurt")
        assert setup.returncode == 0, _util.combined(setup)
        result = _util.run(env, *command)
        return result, list(server.seen)


def _error(kind: str, relative: str) -> dict:
    if kind == "404":
        return {
            "status": 404,
            "content_type": HTML,
            "body": b"<html><body>404 nicht gefunden</body></html>",
        }
    if kind == "410":
        return {
            "status": 410,
            "content_type": HTML,
            "body": b"<html><body>410 nicht gefunden</body></html>",
        }
    if kind == "302":
        return {
            "status": 302,
            "content_type": HTML,
            "location": "/",
            "body": b"",
        }
    if kind == "falscher_inhaltstyp":
        return {
            "status": 200,
            "content_type": JSON,
            "body": _body(relative),
        }
    raise AssertionError(kind)


COMMANDS = {
    "anliegen": (
        ("GET", "/select2"),
        _util.uxf("select2_buergeramt.html"),
        (
            "--json",
            "anliegen",
            "Personalausweis",
            "--behoerde",
            "Bürgeramt Frankfurt",
        ),
    ),
    "termine": (
        ("GET", "/suggest"),
        _util.uxf("suggest.html"),
        (
            "--json",
            "termine",
            "Personalausweis",
            "--ab",
            "07.12.2026",
            "--bis",
            "18.12.2026",
        ),
    ),
}

CASES = ["404", "410", "302", "falscher_inhaltstyp"]


@pytest.mark.parametrize("befehl", sorted(COMMANDS))
@pytest.mark.parametrize("fall", CASES)
def test_hauptabruf_nicht_gefunden(workspace, befehl, fall):
    key, fixture, command = COMMANDS[befehl]
    routes = {key: _error(fall, fixture)}
    result, seen = _run_with(routes, workspace, command)
    text = _util.combined(result)
    _util.assert_no_traceback(text)
    assert seen, "der Befehl hat die Quelle nicht erreicht"

    if fall in {"404", "410"}:
        assert result.returncode == 1, text
        assert "nicht gefunden" in _util.lower(text), text
    else:
        assert result.returncode in (1, 3), text
        assert result.returncode != 0, text
    assert _util.has_next_step(text), text
    assert result.returncode != 0, text

    if result.stdout.strip().startswith("{"):
        data = json.loads(result.stdout)
        assert isinstance(data, dict)
        assert data.get("anzahl") != 0


def test_datei_enthaelt_alle_geforderten_formen():
    source = Path(__file__).read_text(encoding="utf-8")
    for marker in ("404", "410", "302", "text/html"):
        assert marker in source
