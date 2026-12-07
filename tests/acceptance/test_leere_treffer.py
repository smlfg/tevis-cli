"""Leere Trefferliste ist eine Behauptung; Quellhinweise sind Fehler."""

from __future__ import annotations

import pytest

import _util
from fake_server import FakeServer


def _set_kommune(env: dict[str, str], name: str = "Frankfurt") -> None:
    result = _util.run(env, "--json", "kommune", name)
    assert result.returncode == 0, _util.combined(result)


def _run(spec, workspace, *args):
    with FakeServer(spec, _util.REPO) as server:
        env = _util.environment(workspace, server)
        _set_kommune(env)
        return _util.run(env, *args)


def _start_routes(response: str) -> list:
    return [_util.route("/", response)]


def _anliegen_routes(response: str) -> list:
    return [
        _util.route("/", _util.uxf("start.html")),
        _util.route("/select2", response),
    ]


def _termine_routes(response: str) -> list:
    return [
        _util.route("/", _util.uxf("start.html")),
        _util.route("/select2", _util.uxf("select2_buergeramt.html")),
        _util.route("/location", _util.uxf("location.html")),
        _util.route("/location", _util.uxf("location.html"), method="POST"),
        _util.route("/suggest", response),
    ]


def test_behoerden_ausdrueckliche_leermeldung(workspace):
    result = _run(
        _util.custom_spec(_start_routes(_util.fx("start_keine_funktionen.html"))),
        workspace,
        "behoerden",
        "--json",
    )
    assert result.returncode == 0, _util.combined(result)
    data = _util.parse_json(result.stdout)
    assert data["anzahl"] == 0
    _util.assert_no_traceback(_util.combined(result))


def test_behoerden_quellhinweis_ist_kein_leerer_treffer(workspace):
    result = _run(
        _util.custom_spec(_start_routes(_util.fx("start_quellhinweis.html"))),
        workspace,
        "behoerden",
        "--json",
    )
    assert result.returncode != 0, _util.combined(result)
    data = _util.parse_json(result.stdout)
    assert data.get("anzahl") != 0
    assert _util.has_next_step(_util.combined(result)), _util.combined(result)
    _util.assert_no_traceback(_util.combined(result))


def test_anliegen_ausdrueckliche_leermeldung(workspace):
    result = _run(
        _util.custom_spec(_anliegen_routes(_util.fx("select2_keine_treffer.html"))),
        workspace,
        "anliegen",
        "Personalausweis",
        "--behoerde",
        "Bürgeramt Frankfurt",
        "--json",
    )
    assert result.returncode == 0, _util.combined(result)
    data = _util.parse_json(result.stdout)
    assert data["anzahl"] == 0
    _util.assert_no_traceback(_util.combined(result))


def test_anliegen_quellhinweis_ist_kein_leerer_treffer(workspace):
    result = _run(
        _util.custom_spec(_anliegen_routes(_util.fx("select2_quellhinweis.html"))),
        workspace,
        "anliegen",
        "Personalausweis",
        "--behoerde",
        "Bürgeramt Frankfurt",
        "--json",
    )
    assert result.returncode != 0, _util.combined(result)
    data = _util.parse_json(result.stdout)
    assert data.get("anzahl") != 0
    assert _util.has_next_step(_util.combined(result)), _util.combined(result)
    _util.assert_no_traceback(_util.combined(result))


def test_termine_ausdrueckliche_leermeldung(workspace):
    result = _run(
        _util.custom_spec(_termine_routes(_util.uxf("suggest_keine_zeiten.html"))),
        workspace,
        "termine",
        "Personalausweis",
        "--ab",
        "28.12.2026",
        "--bis",
        "10.01.2027",
        "--json",
    )
    assert result.returncode == 0, _util.combined(result)
    data = _util.parse_json(result.stdout)
    assert data["anzahl"] == 0
    _util.assert_no_traceback(_util.combined(result))


def test_termine_quellhinweis_ist_kein_leerer_treffer(workspace):
    result = _run(
        _util.custom_spec(_termine_routes(_util.fx("suggest_quellhinweis.html"))),
        workspace,
        "termine",
        "Personalausweis",
        "--ab",
        "07.12.2026",
        "--bis",
        "18.12.2026",
        "--json",
    )
    assert result.returncode != 0, _util.combined(result)
    data = _util.parse_json(result.stdout)
    assert data.get("anzahl") != 0
    assert _util.has_next_step(_util.combined(result)), _util.combined(result)
    _util.assert_no_traceback(_util.combined(result))


def test_watch_quellhinweis_meldet_nicht_keine_neuen(workspace):
    result = _run(
        _util.custom_spec(_termine_routes(_util.fx("suggest_quellhinweis.html"))),
        workspace,
        "watch",
        "add",
        "Personalausweis",
        "--vor-datum",
        "31.12.2026",
        "--ab",
        "07.12.2026",
        "--bis",
        "18.12.2026",
        "--json",
    )
    assert result.returncode != 0, _util.combined(result)
    text = _util.lower(_util.combined(result))
    assert "keine neuen" not in text, _util.combined(result)
    assert _util.has_next_step(_util.combined(result)), _util.combined(result)
    _util.assert_no_traceback(_util.combined(result))


@pytest.mark.parametrize(
    "args",
    [
        ("termine", "Personalausweis", "--vor", "25:00", "--json"),
        ("termine", "Personalausweis", "--wochentag", "xx", "--json"),
        ("termine", "Personalausweis", "--limit", "0", "--json"),
    ],
)
def test_ungueltiger_filterwert_ist_kein_leerer_treffer(fake, args):
    server, env = fake
    _set_kommune(env)

    result = _util.run(env, *args)
    assert result.returncode == 2, _util.combined(result)
    data = _util.parse_json(result.stdout)
    assert data.get("anzahl") != 0
    allowed = _util.lower(_util.combined(result))
    assert any(
        marker in allowed
        for marker in ("erlaub", "00:00", "23:59", "mo", "limit", "wochentag")
    ), _util.combined(result)
    _util.assert_no_traceback(_util.combined(result))
    assert not [request for request in server.requests if request.path == "/suggest"]
