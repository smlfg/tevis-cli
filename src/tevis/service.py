"""Fachlogik: Behörden, Anliegen, Standorte und freie Termine."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from .client import Client, SourceError
from .kommunen import normalisiere
from .parse import (
    Anliegen,
    Funktionseinheit,
    Slot,
    Standort,
    parse_anliegen,
    parse_funktionseinheiten,
    parse_suggest,
)

WOCHENTAGE = (
    "Montag",
    "Dienstag",
    "Mittwoch",
    "Donnerstag",
    "Freitag",
    "Samstag",
    "Sonntag",
)

HINWEISE = (
    "sitzung ist abgelaufen",
    "sitzung abgelaufen",
    "ungültiger mandant",
    "ungueltiger mandant",
    "zu viele treffer",
    "zu viele termine",
    "schränken sie die suche ein",
    "schraenken sie die suche ein",
    "schränken sie den zeitraum ein",
    "schraenken sie den zeitraum ein",
)


def _nieder(html: str) -> str:
    return html.lower()


def pruefe_hinweise(html: str, kontext: str) -> None:
    nieder = _nieder(html)
    for hinweis in HINWEISE:
        if hinweis in nieder:
            code = 1 if "mandant" in hinweis else 3
            raise SourceError(
                code,
                f"{kontext}: Die Quelle meldet „{hinweis}“ statt einer gültigen Seite.",
                "Sitzung/Kommune prüfen und später erneut versuchen.",
            )


def formatiere_datum(datum: dt.date) -> str:
    return datum.strftime("%d.%m.%Y")


def parse_datum(text: str) -> dt.date:
    return dt.datetime.strptime(text.strip(), "%d.%m.%Y").date()


def wochentag(datum: dt.date) -> str:
    return WOCHENTAGE[datum.weekday()]


def _hat_startmarker(html: str) -> bool:
    nieder = _nieder(html)
    return "schritt 1 von 6" in nieder or "auswahl der funktionseinheit" in nieder


def _stadtname(kommune: str) -> str:
    name = kommune.strip()
    for praefix in (
        "Stadt ",
        "Landkreis ",
        "Verbandsgemeinde ",
        "Gemeinde ",
        "Kreis ",
        "Markt ",
    ):
        if name.startswith(praefix):
            name = name[len(praefix):]
            break
    if " am " in name:
        name = name.split(" am ", 1)[0]
    return name.split()[0] if name else ""


def _ergaenze_stadtname(
    einheiten: list[Funktionseinheit], kommune: str
) -> list[Funktionseinheit]:
    stadt = _stadtname(kommune)
    if not stadt or normalisiere(stadt) in {"die", "gewaehlte"}:
        return einheiten
    for einheit in einheiten:
        if normalisiere(stadt) not in normalisiere(einheit.name):
            einheit.name = f"{einheit.name} {stadt}"
    return einheiten


def lade_funktionseinheiten(client: Client, *, kommune: str) -> list[Funktionseinheit]:
    html = client.get_html(
        "",
        kontext=f"Startseite von {kommune}",
        naechster_schritt="`tevis kommune NAME` prüfen und später erneut versuchen.",
    )
    pruefe_hinweise(html, "Startseite")
    nieder = _nieder(html)
    if "keine funktionseinheiten verfügbar" in nieder:
        return []
    einheiten = parse_funktionseinheiten(html)
    if not einheiten and not _hat_startmarker(html):
        raise SourceError(
            3,
            "Startseite: unerwartete Seite ohne Funktionseinheiten.",
            "`tevis kommune NAME` prüfen und später erneut versuchen.",
        )
    return _ergaenze_stadtname(einheiten, kommune)


def loese_behoerde(
    einheiten: list[Funktionseinheit], suchbegriff: str
) -> Funktionseinheit:
    begriff = suchbegriff.strip()
    if begriff.isdigit():
        for einheit in einheiten:
            if einheit.md == begriff:
                return einheit
    ziel = normalisiere(begriff)
    genau = [e for e in einheiten if normalisiere(e.name) == ziel]
    if genau:
        return genau[0]
    treffer = [e for e in einheiten if ziel in normalisiere(e.name)]
    if len(treffer) == 1:
        return treffer[0]
    if treffer:
        return treffer[0]
    raise SourceError(
        1,
        f"Behörde {suchbegriff!r} nicht gefunden.",
        "`tevis behoerden` zeigt die verfügbaren Funktionseinheiten.",
    )


def ist_buergeramt(einheit: Funktionseinheit) -> bool:
    return "buergeramt" in normalisiere(einheit.name) or "bürgeramt" in einheit.name.lower()


def sortiere_buergeramt_zuerst(
    einheiten: list[Funktionseinheit],
) -> list[Funktionseinheit]:
    return sorted(einheiten, key=lambda e: 0 if ist_buergeramt(e) else 1)


def lade_anliegen(client: Client, md: str, behoerde: str) -> list[Anliegen]:
    html = client.get_html(
        "select2",
        params={"md": md},
        kontext=f"Anliegen von {behoerde}",
        naechster_schritt="`tevis behoerden` prüfen und später erneut versuchen.",
    )
    pruefe_hinweise(html, "Anliegen")
    nieder = _nieder(html)
    anliegen, hidden = parse_anliegen(html)
    if "keine anliegen gefunden" in nieder:
        return []
    if not anliegen and "schritt 2 von 6" not in nieder and "auswahl des anliegens" not in nieder:
        raise SourceError(
            3,
            f"Anliegen von {behoerde}: unerwartete Seite ohne Anliegen.",
            "`tevis behoerden` prüfen und später erneut versuchen.",
        )
    for eintrag in anliegen:
        eintrag.behoerde = behoerde
        eintrag.md = md
        eintrag.mdt = hidden.get("mdt", "")
    return anliegen


def finde_anliegen(begriff: str, anliegen: list[Anliegen]) -> list[Anliegen]:
    ziel = normalisiere(begriff)
    return [eintrag for eintrag in anliegen if ziel in normalisiere(eintrag.name)]


def suche_anliegen(
    client: Client,
    *,
    kommune: str,
    begriff: str,
    behoerde: str | None = None,
) -> list[Anliegen]:
    einheiten = lade_funktionseinheiten(client, kommune=kommune)
    if behoerde:
        einheit = loese_behoerde(einheiten, behoerde)
        anliegen = lade_anliegen(client, einheit.md, einheit.name)
        return finde_anliegen(begriff, anliegen)
    for einheit in sortiere_buergeramt_zuerst(einheiten):
        anliegen = lade_anliegen(client, einheit.md, einheit.name)
        treffer = finde_anliegen(begriff, anliegen)
        if treffer:
            return treffer
    return []


def waehle_anliegen(
    client: Client,
    *,
    kommune: str,
    begriff: str,
    behoerde: str | None = None,
) -> Anliegen:
    treffer = suche_anliegen(
        client, kommune=kommune, begriff=begriff, behoerde=behoerde
    )
    if not treffer:
        raise SourceError(
            1,
            f"Anliegen {begriff!r} nicht gefunden.",
            "`tevis anliegen BEGRIFF` zeigt die verfügbaren Anliegen.",
        )
    ziel = normalisiere(begriff)
    for eintrag in treffer:
        if normalisiere(eintrag.name) == ziel:
            return eintrag
    return treffer[0]


def lade_standorte(
    client: Client, *, mdt: str, cnc_id: str
) -> list[Standort]:
    html = client.get_html(
        "location",
        params={"mdt": mdt, "select_cnc": "1", f"cnc-{cnc_id}": "1"},
        kontext="Standortauswahl",
        naechster_schritt="`tevis anliegen BEGRIFF` prüfen und später erneut versuchen.",
    )
    pruefe_hinweise(html, "Standortauswahl")
    standorte = _parse_standorte(html)
    if not standorte:
        raise SourceError(
            3,
            "Standortauswahl: unerwartete Seite ohne Standorte.",
            "Später erneut versuchen.",
        )
    return standorte


def _parse_standorte(html: str) -> list[Standort]:
    from .parse import parse_standorte

    return parse_standorte(html)


def loese_standort(standorte: list[Standort], suchbegriff: str | None) -> Standort:
    if suchbegriff:
        ziel = normalisiere(suchbegriff)
        genau = [s for s in standorte if normalisiere(s.name) == ziel]
        if genau:
            return genau[0]
        treffer = [s for s in standorte if ziel in normalisiere(s.name)]
        if treffer:
            return treffer[0]
        raise SourceError(
            1,
            f"Standort {suchbegriff!r} nicht gefunden.",
            "Ohne --standort wird „Zentrale“ oder der erste Standort gewählt.",
        )
    for standort in standorte:
        if "zentrale" in normalisiere(standort.name):
            return standort
    return standorte[0]


def waehle_location(client: Client, *, standort: Standort, mdt: str, cnc_id: str) -> None:
    client.post_erlaube_redirect(
        "location",
        {
            "loc": standort.loc,
            "gps_lat": standort.gps_lat,
            "gps_long": standort.gps_long,
            "select_location": "Standort auswählen",
        },
        params={"mdt": mdt, "select_cnc": "1", f"cnc-{cnc_id}": "1"},
        kontext="Standort wählen",
        naechster_schritt="Später erneut versuchen.",
    )


def _parse_suggest_antwort(html: str) -> "SuggestDaten":
    pruefe_hinweise(html, "Terminvorschläge")
    seite = parse_suggest(html)
    nieder = _nieder(html)
    if seite.leer:
        seite.slots = []
        return SuggestDaten(seite=seite, leer=True)
    if not seite.slots:
        if "schritt 4 von 6" in nieder or "terminvorschläge" in nieder:
            return SuggestDaten(seite=seite, leer=True)
        raise SourceError(
            3,
            "Terminvorschläge: unerwartete Seite ohne Kalender.",
            "Später erneut versuchen.",
        )
    return SuggestDaten(seite=seite, leer=False)


@dataclass
class SuggestDaten:
    seite: object
    leer: bool


@dataclass
class TermineErgebnis:
    kommunen_name: str
    base_url: str
    anliegen: Anliegen
    standort: Standort | None
    slots: list[Slot]
    ab: dt.date
    bis: dt.date
    leer: bool = False


def hole_slots(
    client: Client,
    *,
    anliegen: Anliegen,
    standort: Standort,
    mdt: str,
    ab: dt.date | None,
    bis: dt.date | None,
    heute: dt.date,
) -> tuple[list[Slot], dt.date, dt.date, bool]:
    ab = ab or heute
    default_bis = heute + dt.timedelta(days=11)
    slots: list[Slot] = []
    leer = False

    def filter_params(von: dt.date, bis_datum: dt.date) -> dict[str, str]:
        params = {
            "loc": standort.loc,
            "mdt": mdt or "0",
            f"cnc-{anliegen.cnc_id}": "1",
            "filter_date_from": formatiere_datum(von),
            "filter_date_to": formatiere_datum(bis_datum),
        }
        return params

    def seite_laden(params: dict[str, str] | None) -> SuggestDaten:
        html = client.get_html(
            "suggest",
            params=params,
            kontext="Terminvorschläge",
            naechster_schritt="Später erneut versuchen.",
        )
        return _parse_suggest_antwort(html)

    if bis is not None and ab > default_bis:
        ziel_bis = bis
        daten = seite_laden(filter_params(ab, ziel_bis))
        fenster_von = _datum_oder(parse_datum_optional(daten.seite.date_from), ab)
        fenster_bis = _datum_oder(parse_datum_optional(daten.seite.date_to), ziel_bis)
        if daten.leer:
            return [], ab, bis, True
        slots.extend(daten.seite.slots)
    else:
        daten = seite_laden(None)
        fenster_von = _datum_oder(parse_datum_optional(daten.seite.date_from), heute)
        fenster_bis = _datum_oder(parse_datum_optional(daten.seite.date_to), default_bis)
        if daten.leer:
            leer = True
        else:
            slots.extend(daten.seite.slots)
        ziel_bis = bis if bis is not None else fenster_bis
        schutz = 0
        while bis is not None and fenster_bis < bis and schutz < 8:
            schutz += 1
            naechste_von = fenster_bis + dt.timedelta(days=1)
            if naechste_von > bis:
                break
            daten = seite_laden(filter_params(naechste_von, bis))
            neue_bis = _datum_oder(parse_datum_optional(daten.seite.date_to), bis)
            if daten.leer:
                leer = True
                fenster_bis = neue_bis
                break
            slots.extend(daten.seite.slots)
            if neue_bis <= fenster_bis:
                fenster_bis = bis
            else:
                fenster_bis = neue_bis
        if leer and not slots:
            return [], ab, bis, True

    if not slots:
        # gültige Kalenderseite ohne Termine
        return [], ab, bis if bis is not None else fenster_bis, True
    return slots, ab, bis if bis is not None else fenster_bis, leer


def parse_datum_optional(text: str) -> dt.date | None:
    if not text:
        return None
    try:
        return parse_datum(text)
    except ValueError:
        return None


def _datum_oder(datum: dt.date | None, standard: dt.date) -> dt.date:
    return datum or standard
