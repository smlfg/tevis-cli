"""Clientseitige Filter greifen vor --limit und laden Folgeseiten nach."""

from __future__ import annotations

import _util


def _set_kommune(env: dict[str, str], name: str = "Frankfurt") -> None:
    result = _util.run(env, "--json", "kommune", name)
    assert result.returncode == 0, _util.combined(result)


def _suggest_requests(server) -> list:
    return [request for request in server.requests if request.path == "/suggest"]


def test_limit_mit_standortfilter_ueber_zwei_seiten(fake):
    server, env = fake
    _set_kommune(env)

    result = _util.run(
        env,
        "termine",
        "Personalausweis",
        "--standort",
        "Bürgeramt Außenstelle Harheim",
        "--bis",
        "31.12.2026",
        "--limit",
        "3",
        "--json",
    )
    assert result.returncode == 0, _util.combined(result)
    data = _util.parse_json(result.stdout)
    assert data["anzahl"] == 3
    termine = data["termine"]
    assert len(termine) == 3
    for termin in termine:
        assert termin["standort"] == "Bürgeramt Außenstelle Harheim", termin
        assert termin["datum"] == "21.12.2026", termin

    requests = _suggest_requests(server)
    assert len(requests) >= 2, "Folgeseite wurde nicht nachgeladen"
    assert any("filter_date_from" in request.query for request in requests), [
        request.query for request in requests
    ]


def test_limit_ohne_filter_ueberschreitet_die_erste_seite(fake):
    server, env = fake
    _set_kommune(env)

    result = _util.run(
        env,
        "termine",
        "Personalausweis",
        "--bis",
        "31.12.2026",
        "--limit",
        "12",
        "--json",
    )
    assert result.returncode == 0, _util.combined(result)
    data = _util.parse_json(result.stdout)
    assert data["anzahl"] == 12
    termine = data["termine"]
    assert len(termine) == 12
    eindeutig = {
        (termin["datum"], termin["uhrzeit"], termin["standort"])
        for termin in termine
    }
    assert len(eindeutig) == 12, eindeutig

    requests = _suggest_requests(server)
    assert len(requests) >= 2, "zweite Seite wurde nicht geladen"
