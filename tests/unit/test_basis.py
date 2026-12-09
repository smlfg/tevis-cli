"""Tests für die Ermittlung von Basis-URL und Kommunenname."""

from __future__ import annotations

import argparse

from tevis import cli, store


def _args(url: str | None = None) -> argparse.Namespace:
    return argparse.Namespace(url=url)


def test_explizite_url_einer_anderen_kommune_nutzt_deren_namen(monkeypatch) -> None:
    monkeypatch.delenv("TEVIS_BASE_URL", raising=False)
    monkeypatch.setattr(store, "standard_base_url", lambda: "https://tevis.ekom21.de/fra/")
    monkeypatch.setattr(store, "standard_kommune", lambda: "Frankfurt am Main")

    url, kommune = cli._basis(_args("https://tevis.ekom21.de/dar/"))

    assert url == "https://tevis.ekom21.de/dar/"
    assert kommune == "Darmstadt"


def test_unbekannte_explizite_url_erbt_keinen_standardnamen(monkeypatch) -> None:
    monkeypatch.delenv("TEVIS_BASE_URL", raising=False)
    monkeypatch.setattr(store, "standard_base_url", lambda: "https://tevis.ekom21.de/fra/")
    monkeypatch.setattr(store, "standard_kommune", lambda: "Frankfurt am Main")

    _url, kommune = cli._basis(_args("https://beispiel.example/tevis/"))

    assert kommune == "die gewählte Instanz"


def test_fake_server_env_behaelt_gewaehlte_kommune(monkeypatch) -> None:
    monkeypatch.setenv("TEVIS_BASE_URL", "http://127.0.0.1:54321/")
    monkeypatch.setattr(store, "standard_base_url", lambda: "https://tevis.ekom21.de/fra/")
    monkeypatch.setattr(store, "standard_kommune", lambda: "Frankfurt am Main")

    url, kommune = cli._basis(_args())

    assert url == "http://127.0.0.1:54321/"
    assert kommune == "Frankfurt am Main"
