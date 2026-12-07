"""Hilfen für die Akzeptanztests von tevis (nur Standardbibliothek)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HARNESS = REPO / "tests" / "harness"
FIXTURES = REPO / "tests" / "fixtures"
TMP_ROOT = REPO / "scratch" / "tmp"
MODULE = "tevis"

if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

from ux_spec import Route, UxSpec  # noqa: E402


def workspace(prefix: str = "tevis-acc-") -> Path:
    """Temporäres Arbeitsverzeichnis ausschließlich unter scratch/tmp."""
    TMP_ROOT.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=prefix, dir=TMP_ROOT))


def environment(ws: Path, server=None, **extra: object) -> dict[str, str]:
    ws = Path(ws)
    home = ws / "home"
    config = ws / "xdg" / "config"
    state = ws / "xdg" / "state"
    cache = ws / "xdg" / "cache"
    for path in (home, config, state, cache):
        path.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update(
        {
            "PYTHONPATH": os.pathsep.join([str(REPO), str(HARNESS)]),
            "ACCEPTANCE_SANDBOX": "1",
            "ACCEPTANCE_NET_LOG": str(ws / "net.log"),
            "TMPDIR": str(TMP_ROOT),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(config),
            "XDG_STATE_HOME": str(state),
            "XDG_CACHE_HOME": str(cache),
            "TEVIS_HEUTE": "2026-12-07",
            "PYTHONUNBUFFERED": "1",
            "NO_COLOR": "1",
            "TERM": "xterm-256color",
        }
    )
    if server is not None:
        env["TEVIS_BASE_URL"] = server.base_url
    env.update({str(key): str(value) for key, value in extra.items()})
    return env


def command(*args: object) -> list[str]:
    return [sys.executable, "-m", MODULE, *(str(arg) for arg in args)]


def run(
    env: dict[str, str],
    *args: object,
    timeout: float = 180,
    input: str | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command(*args),
        env=env,
        cwd=REPO,
        input=input,
        text=True,
        capture_output=True,
        timeout=timeout,
    )


def run_tty(
    env: dict[str, str],
    *args: object,
    inputs: tuple[tuple[str | None, str], ...] = (),
    timeout: float = 90,
) -> tuple[int, str]:
    """Startet das Tool in einem echten PTY und beantwortet Prompts."""
    from ux_session import PtySession

    session = PtySession(command(*args), env=env, cwd=REPO)
    try:
        for prompt, answer in inputs:
            if prompt is not None:
                if not session.expect(prompt, timeout=timeout):
                    raise AssertionError(
                        f"Prompt {prompt!r} nicht gesehen. Ausgabe bisher:\n"
                        + session.transcript
                    )
            session.send_line(answer)
        code = session.wait_exit(timeout)
        text = session.transcript
    finally:
        session.close()
    return (-1 if code is None else code), text


def parse_json(text: str) -> dict:
    stripped = text.strip()
    if not stripped:
        raise AssertionError("stdout ist leer, erwartet wurde ein JSON-Objekt")
    data = json.loads(stripped)
    if not isinstance(data, dict):
        raise AssertionError(f"JSON ist kein Objekt: {type(data)!r}")
    return data


def combined(result: subprocess.CompletedProcess[str]) -> str:
    return (result.stdout or "") + "\n" + (result.stderr or "")


def lower(text: str) -> str:
    return text.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")


def has_next_step(text: str) -> bool:
    return any(
        marker in lower(text)
        for marker in ("naechster schritt", "naechste", "spaeter erneut")
    )


def assert_no_traceback(text: str) -> None:
    assert "Traceback (most recent call last)" not in text, text


def custom_spec(routes: list[Route]) -> UxSpec:
    return UxSpec(meta={"tool": "tevis", "base_url_env": "TEVIS_BASE_URL"}, routes=routes)


def route(
    path: str,
    response: str,
    method: str = "GET",
    status: int = 200,
    content_type: str = "text/html; charset=utf-8",
    query_contains: str | None = None,
) -> Route:
    return Route(
        method=method,
        path=path,
        response=str(REPO / response),
        status=status,
        content_type=content_type,
        query_contains=query_contains,
    )


def fx(name: str) -> str:
    return f"tests/fixtures/acceptance/{name}"


def uxf(name: str) -> str:
    return f"tests/fixtures/ux/{name}"
