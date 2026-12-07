"""Lokale Konfiguration, Profil und Zustand (XDG, Rechte 0700/0600)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

APP = "tevis-cli"


def _home() -> Path:
    return Path(os.environ.get("HOME") or Path.home())


def _xdg(variable: str, standard: str) -> Path:
    wert = os.environ.get(variable)
    return Path(wert) if wert else _home() / standard


def config_dir() -> Path:
    return _xdg("XDG_CONFIG_HOME", ".config") / APP


def state_dir() -> Path:
    return _xdg("XDG_STATE_HOME", ".local/state") / APP


def cache_dir() -> Path:
    return _xdg("XDG_CACHE_HOME", ".cache") / APP


def config_datei() -> Path:
    return config_dir() / "config.json"


def profil_datei() -> Path:
    return config_dir() / "profil"


def letzte_termine_datei() -> Path:
    return state_dir() / "letzte-termine.json"


def watches_datei() -> Path:
    return state_dir() / "watches.json"


def _privat_verzeichnis(pfad: Path) -> None:
    pfad.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(pfad, 0o700)
    except OSError:
        pass


def _lies_json(pfad: Path, standard: Any) -> Any:
    try:
        with pfad.open("r", encoding="utf-8") as datei:
            return json.load(datei)
    except (OSError, ValueError):
        return standard


def _schreibe_json(pfad: Path, daten: Any) -> None:
    _privat_verzeichnis(pfad.parent)
    text = json.dumps(daten, ensure_ascii=False, indent=2) + "\n"
    fd = os.open(pfad, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as datei:
            datei.write(text)
    finally:
        try:
            os.chmod(pfad, 0o600)
        except OSError:
            pass


# Konfiguration ---------------------------------------------------------------


def lade_config() -> dict:
    daten = _lies_json(config_datei(), {})
    return daten if isinstance(daten, dict) else {}


def speichere_config(kommune: str, base_url: str) -> None:
    _schreibe_json(
        config_datei(),
        {"kommune": kommune, "base_url": base_url},
    )


def standard_base_url() -> str | None:
    url = lade_config().get("base_url")
    return str(url) if url else None


def standard_kommune() -> str | None:
    name = lade_config().get("kommune")
    return str(name) if name else None


# Profil ----------------------------------------------------------------------


def lade_profil() -> dict:
    daten = _lies_json(profil_datei(), {})
    return daten if isinstance(daten, dict) else {}


def speichere_profil(name: str, email: str, telefon: str = "") -> None:
    _schreibe_json(
        profil_datei(),
        {"name": name, "email": email, "telefon": telefon},
    )


def loesche_profil() -> None:
    try:
        profil_datei().unlink()
    except OSError:
        pass


def profil_aus_env() -> dict:
    name = os.environ.get("TEVIS_NAME", "").strip()
    email = os.environ.get("TEVIS_EMAIL", "").strip()
    telefon = os.environ.get("TEVIS_TELEFON", "").strip()
    if name and email:
        return {"name": name, "email": email, "telefon": telefon}
    return {}


def aktuelles_profil() -> dict:
    profil = lade_profil()
    if profil.get("name") and profil.get("email"):
        return profil
    return profil_aus_env()


# Letzte Terminliste und Watches ---------------------------------------------


def lade_letzte_termine() -> dict:
    daten = _lies_json(letzte_termine_datei(), {})
    return daten if isinstance(daten, dict) else {}


def speichere_letzte_termine(daten: dict) -> None:
    _schreibe_json(letzte_termine_datei(), daten)


def lade_watches() -> list[dict]:
    daten = _lies_json(watches_datei(), [])
    return [eintrag for eintrag in daten if isinstance(eintrag, dict)]


def speichere_watches(watches: list[dict]) -> None:
    _schreibe_json(watches_datei(), watches)
