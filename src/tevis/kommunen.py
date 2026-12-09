"""Im Paket hinterlegte TEVIS-Instanzen und Namensauflösung."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

_UMLAUTE = str.maketrans(
    {
        "ä": "ae",
        "ö": "oe",
        "ü": "ue",
        "ß": "ss",
        "Ä": "Ae",
        "Ö": "Oe",
        "Ü": "Ue",
    }
)


def normalisiere(text: str) -> str:
    """Kleinschreibung und Umlaute/ß vereinheitlichen."""
    return text.translate(_UMLAUTE).lower().strip()


@dataclass(frozen=True)
class Kommune:
    name: str
    url: str
    kennungen: tuple[str, ...] = ()

    def passt(self, suchbegriff: str) -> bool:
        begriff = normalisiere(suchbegriff)
        if not begriff:
            return True
        kandidaten = (self.name, *self.kennungen)
        return any(begriff in normalisiere(kandidat) for kandidat in kandidaten)


# Stand 07.12.2026, jede URL einmal lesend mit HTTP 200 und "Schritt 1 von 6"
# geprüft. Die Kürzel sind die Pfadsegmente unter tevis.ekom21.de.
KOMMUNEN: tuple[Kommune, ...] = (
    Kommune("Frankfurt am Main", "https://tevis.ekom21.de/fra/", ("fra", "frankfurt")),
    Kommune("Darmstadt", "https://tevis.ekom21.de/dar/", ("dar",)),
    Kommune(
        "Darmstadt-Dieburg",
        "https://tevis.ekom21.de/stdar/",
        ("stdar", "dieburg"),
    ),
    Kommune("Schmitten", "https://tevis.ekom21.de/ttz/", ("ttz",)),
    Kommune("Eiterfeld", "https://tevis.ekom21.de/etd/", ("etd",)),
    Kommune("ekom21 Bürgerservice", "https://tevis.ekom21.de/ek21/", ("ek21",)),
    Kommune("Stadt Offenbach", "https://tevis.ekom21.de/offkul/", ("offkul", "offenbach")),
    Kommune("hbe Bürgerservice", "https://tevis.ekom21.de/hbe/", ("hbe",)),
    Kommune(
        "Landkreis Lüneburg",
        "https://landkreis-lueneburg.termine-reservieren.online/",
        ("lueneburg",),
    ),
    Kommune(
        "Verbandsgemeinde Konz",
        "https://vg-konz.termine-reservieren.online/",
        ("konz",),
    ),
    Kommune(
        "Stadt Oranienburg",
        "https://stadt-oranienburg.termine-reservieren.online/",
        ("oranienburg",),
    ),
)


def suche(begriff: str | None) -> list[Kommune]:
    """Alle Kommunen, deren Name oder Kürzel den Begriff enthält."""
    if begriff is None:
        return list(KOMMUNEN)
    return [kommune for kommune in KOMMUNEN if kommune.passt(begriff)]


def finde(begriff: str, kandidaten: Iterable[Kommune] | None = None) -> list[Kommune]:
    """Treffer für einen Suchbegriff (Substring, Umlaute egal)."""
    quelle = list(KOMMUNEN if kandidaten is None else kandidaten)
    return [kommune for kommune in quelle if kommune.passt(begriff)]


def name_zu_url(url: str | None) -> str | None:
    """Name der bekannten Kommune zu einer Basis-URL (ohne Schrägstrich-Vergleich)."""
    if not url:
        return None
    ziel = str(url).rstrip("/")
    for kommune in KOMMUNEN:
        if kommune.url.rstrip("/") == ziel:
            return kommune.name
    return None
