"""Kommandozeile für tevis."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
from dataclasses import dataclass

from . import __version__, store
from .client import Client, SourceError
from .kommunen import name_zu_url, suche
from .parse import parse_personalformular
from .service import (
    Anliegen,
    formatiere_datum,
    hole_slots,
    lade_standorte,
    loese_standort,
    parse_datum,
    suche_anliegen,
    waehle_anliegen,
    waehle_location,
    wochentag,
)

WOCHENTAG_KUERZEL = {
    "mo": 0,
    "di": 1,
    "mi": 2,
    "do": 3,
    "fr": 4,
    "sa": 5,
    "so": 6,
}
WOCHENTAG_ERLAUBT = "mo,di,mi,do,fr,sa,so"


class UsageError(Exception):
    """Ungültige Eingabe; Exit-Code 2."""


class TevisParser(argparse.ArgumentParser):
    def error(self, message: str):  # noqa: D401 - argparse-Schnittstelle
        raise UsageError(message)


# ---------------------------------------------------------------------------
# Parser


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Genau ein JSON-Objekt ausgeben (sonst lesbare Tabelle).",
    )
    parser.add_argument(
        "--url",
        default=argparse.SUPPRESS,
        metavar="URL",
        help="Basis-URL einer TEVIS-Instanz für diesen Aufruf.",
    )


def _add_termine_optionen(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--behoerde", metavar="NAME", help="Funktionseinheit per Name oder md.")
    parser.add_argument("--standort", metavar="NAME", help="Standort per Name (Teiltreffer).")
    parser.add_argument("--ab", metavar="TT.MM.JJJJ", help="Frühestes Datum (inklusive).")
    parser.add_argument("--bis", metavar="TT.MM.JJJJ", help="Spätestes Datum (inklusive).")
    parser.add_argument("--vor", metavar="HH:MM", help="Nur Termine strikt vor dieser Uhrzeit.")
    parser.add_argument("--nach", metavar="HH:MM", help="Nur Termine ab dieser Uhrzeit.")
    parser.add_argument(
        "--wochentag",
        metavar="MO,DI",
        help=f"Komma-Liste aus {WOCHENTAG_ERLAUBT}.",
    )
    parser.add_argument("--limit", metavar="N", help="Maximale Trefferzahl (Standard 20).")


def baue_parser() -> TevisParser:
    parser = TevisParser(
        prog="tevis",
        description=(
            "Inoffizielles CLI für den TEVIS-Terminservice (Kommunix/ekom21). "
            "Kein Login; persönliche Daten liegen lokal im Profil."
        ),
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Genau ein JSON-Objekt ausgeben (gilt vor und nach dem Unterkommando).",
    )
    parser.add_argument("--url", metavar="URL", help="Basis-URL einer TEVIS-Instanz.")
    parser.add_argument(
        "--version", action="version", version=f"tevis {__version__}"
    )
    unter = parser.add_subparsers(dest="befehl")

    p = unter.add_parser("kommunen", help="Bekannte TEVIS-Instanzen auflisten.")
    _add_common(p)
    p.add_argument("name", nargs="?", metavar="NAME", help="Teiltreffer im Kommunennamen.")

    p = unter.add_parser("kommune", help="Standard-Kommune setzen.")
    _add_common(p)
    p.add_argument("name", metavar="NAME", help="Stadtname oder TEVIS-Kürzel.")

    p = unter.add_parser("behoerden", help="Funktionseinheiten der Kommune anzeigen.")
    _add_common(p)

    p = unter.add_parser("anliegen", help="Anliegen per Name suchen.")
    _add_common(p)
    p.add_argument("begriff", metavar="BEGRIFF", help="Suchbegriff (Teiltreffer).")
    p.add_argument("--behoerde", metavar="NAME", help="Nur diese Funktionseinheit durchsuchen.")

    p = unter.add_parser("termine", help="Nächste freie Termine anzeigen und filtern.")
    _add_common(p)
    p.add_argument("anliegen", metavar="ANLIEGEN", help="Anliegen per Name.")
    _add_termine_optionen(p)

    p = unter.add_parser("buchen", help="Termin aus der letzten Liste verbindlich buchen.")
    _add_common(p)
    p.add_argument("nr", metavar="NR", help="Nummer aus der letzten `tevis termine`-Liste.")
    p.add_argument(
        "--confirm",
        action="store_true",
        help="Ohne Rückfrage alle Schritte senden (nur für Agenten).",
    )

    p = unter.add_parser("watch", help="Auf früher frei werdende Termine warten.")
    _add_common(p)
    p.add_argument(
        "aktion",
        nargs="?",
        choices=["add", "list", "remove"],
        help="add, list oder remove (ohne Angabe: alle Watches prüfen).",
    )
    p.add_argument("wert", nargs="?", metavar="ANLIEGEN/NR", help="Anliegen (add) oder Nummer (remove).")
    p.add_argument("--vor-datum", metavar="TT.MM.JJJJ", help="Watch bis zu diesem Datum (Pflicht bei add).")
    p.add_argument("--einmal", action="store_true", help="Nur einen Prüfdurchlauf ausführen.")
    _add_termine_optionen(p)

    p = unter.add_parser("profil", help="Name, E-Mail und optional Telefon lokal speichern.")
    _add_common(p)
    p.add_argument("--loeschen", action="store_true", help="Lokales Profil löschen.")

    return parser


# ---------------------------------------------------------------------------
# Hilfen


def _ist_json(args: argparse.Namespace) -> bool:
    return bool(getattr(args, "json", False)) or not sys.stdout.isatty()


def _interaktiv(args: argparse.Namespace) -> bool:
    return (
        sys.stdin.isatty()
        and sys.stdout.isatty()
        and not bool(getattr(args, "json", False))
    )


def _json_ausgeben(daten: dict) -> None:
    sys.stdout.write(json.dumps(daten, ensure_ascii=False) + "\n")


def _fehler_ausgeben(
    json_mode: bool,
    code: int,
    message: str,
    next_step: str | None = None,
) -> int:
    if json_mode:
        daten: dict = {"fehler": message, "exit": code, "anzahl": None}
        if next_step:
            daten["naechster-schritt"] = next_step
        sys.stdout.write(json.dumps(daten, ensure_ascii=False) + "\n")
    sys.stderr.write(f"Fehler: {message}\n")
    if next_step:
        sys.stderr.write(f"Nächster Schritt: {next_step}\n")
    return code


def _heute() -> dt.date:
    fix = os.environ.get("TEVIS_HEUTE", "").strip()
    if fix:
        try:
            return dt.date.fromisoformat(fix)
        except ValueError:
            raise UsageError(
                f"TEVIS_HEUTE={fix!r} ist kein Datum im Format JJJJ-MM-TT."
            )
    return dt.date.today()


def _basis(args: argparse.Namespace) -> tuple[str, str]:
    explizit_url = getattr(args, "url", None)
    env_url = os.environ.get("TEVIS_BASE_URL")
    url = explizit_url or env_url or store.standard_base_url()
    if not url:
        raise SourceError(
            4,
            "Keine Standard-Kommune gesetzt.",
            "Zuerst `tevis kommune NAME` ausführen oder --url bzw. TEVIS_BASE_URL setzen.",
        )
    kommune = name_zu_url(str(url))
    if kommune is None:
        if explizit_url:
            # --url auf eine unbekannte Instanz: kein Standardname erfinden.
            kommune = "die gewählte Instanz"
        else:
            # TEVIS_BASE_URL (z. B. Fake-Server) übernimmt die gewählte Kommune.
            kommune = store.standard_kommune() or "die gewählte Instanz"
    return str(url), kommune


@dataclass
class Filter:
    ab: dt.date | None = None
    bis: dt.date | None = None
    vor: str | None = None
    nach: str | None = None
    wochentage: set[int] | None = None
    limit: int = 20
    standort: str | None = None


def _parse_uhrzeit(wert: str, option: str) -> str:
    treffer = re.fullmatch(r"(\d{1,2}):(\d{2})", wert.strip())
    if not treffer:
        raise UsageError(
            f"{option}: ungültige Uhrzeit {wert!r}; erlaubt HH:MM von 00:00 bis 23:59."
        )
    stunde, minute = int(treffer.group(1)), int(treffer.group(2))
    if stunde > 23 or minute > 59:
        raise UsageError(
            f"{option}: ungültige Uhrzeit {wert!r}; erlaubt 00:00 bis 23:59."
        )
    return f"{stunde:02d}:{minute:02d}"


def _parse_datum_opt(wert: str | None, option: str) -> dt.date | None:
    if not wert:
        return None
    try:
        return parse_datum(wert)
    except ValueError:
        raise UsageError(
            f"{option}: ungültiges Datum {wert!r}; erlaubt TT.MM.JJJJ (z. B. 24.12.2026)."
        )


def _parse_wochentage(wert: str | None) -> set[int] | None:
    if not wert:
        return None
    ergebnis: set[int] = set()
    for teil in wert.split(","):
        kuerzel = teil.strip().lower()
        if not kuerzel:
            continue
        if kuerzel not in WOCHENTAG_KUERZEL:
            raise UsageError(
                f"--wochentag: unbekannter Wert {teil!r}; erlaubt sind {WOCHENTAG_ERLAUBT}."
            )
        ergebnis.add(WOCHENTAG_KUERZEL[kuerzel])
    if not ergebnis:
        raise UsageError(
            f"--wochentag: keine gültigen Werte; erlaubt sind {WOCHENTAG_ERLAUBT}."
        )
    return ergebnis


def _filter_aus_args(args: argparse.Namespace) -> Filter:
    ab = _parse_datum_opt(getattr(args, "ab", None), "--ab")
    bis = _parse_datum_opt(getattr(args, "bis", None), "--bis")
    if ab and bis and ab > bis:
        raise UsageError("--ab darf nicht nach --bis liegen.")
    vor = getattr(args, "vor", None)
    nach = getattr(args, "nach", None)
    vor = _parse_uhrzeit(vor, "--vor") if vor else None
    nach = _parse_uhrzeit(nach, "--nach") if nach else None
    wochentage = _parse_wochentage(getattr(args, "wochentag", None))
    limit_roh = getattr(args, "limit", None)
    if limit_roh is None:
        limit = 20
    else:
        try:
            limit = int(limit_roh)
        except (TypeError, ValueError):
            raise UsageError(f"--limit: erlaubt ist eine positive Ganzzahl, nicht {limit_roh!r}.")
        if limit <= 0:
            raise UsageError("--limit: erlaubt ist eine positive Ganzzahl (mindestens 1).")
    return Filter(
        ab=ab,
        bis=bis,
        vor=vor,
        nach=nach,
        wochentage=wochentage,
        limit=limit,
        standort=getattr(args, "standort", None),
    )


def _filtere(slots, filter_: Filter) -> list:
    ergebnis = []
    gesehen = set()
    for slot in slots:
        try:
            datum = parse_datum(slot.datum)
        except ValueError:
            continue
        if filter_.ab and datum < filter_.ab:
            continue
        if filter_.bis and datum > filter_.bis:
            continue
        if filter_.vor and slot.uhrzeit >= filter_.vor:
            continue
        if filter_.nach and slot.uhrzeit < filter_.nach:
            continue
        if filter_.wochentage is not None and datum.weekday() not in filter_.wochentage:
            continue
        if filter_.standort:
            from .kommunen import normalisiere

            if normalisiere(filter_.standort) not in normalisiere(slot.standort):
                continue
        schluessel = (slot.datum, slot.uhrzeit, slot.standort)
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        ergebnis.append(slot)
    ergebnis.sort(key=lambda s: (parse_datum(s.datum), s.uhrzeit))
    return ergebnis[: filter_.limit]


def _termine_abfragen(
    client: Client,
    *,
    kommune: str,
    args: argparse.Namespace,
    filter_: Filter,
    heute: dt.date,
    bis_extra: dt.date | None = None,
) -> tuple[Anliegen, object, list, dt.date, dt.date]:
    anliegen = waehle_anliegen(
        client,
        kommune=kommune,
        begriff=args.anliegen,
        behoerde=getattr(args, "behoerde", None),
    )
    standorte = lade_standorte(client, mdt=anliegen.mdt, cnc_id=anliegen.cnc_id)
    standort = loese_standort(standorte, filter_.standort)
    waehle_location(client, standort=standort, mdt=anliegen.mdt, cnc_id=anliegen.cnc_id)
    bis = filter_.bis or bis_extra
    slots, zeitraum_ab, zeitraum_bis, _leer = hole_slots(
        client,
        anliegen=anliegen,
        standort=standort,
        mdt=anliegen.mdt,
        ab=filter_.ab,
        bis=bis,
        heute=heute,
    )
    return anliegen, standort, slots, zeitraum_ab, zeitraum_bis


def _slot_dict(nr: int, slot) -> dict:
    return {
        "nr": nr,
        "datum": slot.datum,
        "wochentag": wochentag(parse_datum(slot.datum)),
        "uhrzeit": slot.uhrzeit,
        "standort": slot.standort,
    }


def _tabelle_termine(termine: list[dict]) -> str:
    zeilen = [f"{'Nr':<2}  {'Datum':<10}  {'Wochentag':<10} {'Uhrzeit':<8} Standort"]
    for termin in termine:
        zeilen.append(
            f"{termin['nr']:<2}  {termin['datum']:<10}  "
            f"{termin['wochentag']:<10} {termin['uhrzeit']:<8} {termin['standort']}"
        )
    return "\n".join(zeilen)


# ---------------------------------------------------------------------------
# Unterkommandos


def cmd_kommunen(args: argparse.Namespace, json_mode: bool) -> int:
    treffer = suche(getattr(args, "name", None))
    if getattr(args, "name", None) and not treffer:
        raise SourceError(
            1,
            f"Kommune {args.name!r} nicht gefunden.",
            "`tevis kommunen` listet alle bekannten Instanzen.",
        )
    standard_url = store.standard_base_url()
    standard_name = store.standard_kommune()
    eintraege = []
    for kommune in treffer:
        ist_standard = (
            (standard_url is not None and kommune.url == standard_url)
            or (standard_name is not None and kommune.name == standard_name)
        )
        eintraege.append(
            {
                "name": kommune.name,
                "url": kommune.url,
                "standard": ist_standard,
            }
        )
    if json_mode:
        _json_ausgeben({"anzahl": len(eintraege), "kommunen": eintraege})
        return 0
    zeilen = [f"{'Name':<32}  {'Basis-URL':<52}  Standard"]
    for eintrag in eintraege:
        zeilen.append(
            f"{eintrag['name']:<32}  {eintrag['url']:<52}  "
            f"{'ja' if eintrag['standard'] else ''}"
        )
    print("\n".join(zeilen))
    return 0


def cmd_kommune(args: argparse.Namespace, json_mode: bool) -> int:
    treffer = suche(args.name)
    if not treffer:
        raise SourceError(
            1,
            f"Kommune {args.name!r} nicht gefunden.",
            "`tevis kommunen` listet alle bekannten Instanzen.",
        )
    if len(treffer) > 1:
        if _interaktiv(args):
            print("Mehrere Kommunen passen; bitte auswählen:")
            for index, kommune in enumerate(treffer, start=1):
                print(f"{index}) {kommune.name} ({kommune.url})")
            try:
                antwort = input(f"Auswahl [1-{len(treffer)}]: ").strip()
            except EOFError:
                raise UsageError("Keine Auswahl getroffen; bitte Namen genauer angeben.")
            if not antwort.isdigit() or not 1 <= int(antwort) <= len(treffer):
                raise UsageError("Ungültige Auswahl; bitte Namen genauer angeben.")
            kommune = treffer[int(antwort) - 1]
        else:
            liste = ", ".join(f"{e.name} ({e.url})" for e in treffer)
            raise UsageError(
                f"Mehrere Kommunen passen zu {args.name!r}: {liste}. "
                "Bitte Namen genauer angeben."
            )
    else:
        kommune = treffer[0]
    url = (
        getattr(args, "url", None)
        or os.environ.get("TEVIS_BASE_URL")
        or kommune.url
    )
    store.speichere_config(kommune.name, str(url))
    if json_mode:
        _json_ausgeben(
            {"kommune": kommune.name, "base_url": str(url), "gespeichert": True}
        )
    else:
        print(f"Standard-Kommune: {kommune.name}")
    return 0


def cmd_behoerden(args: argparse.Namespace, json_mode: bool) -> int:
    from .service import lade_funktionseinheiten

    url, kommune = _basis(args)
    with Client(url) as client:
        einheiten = lade_funktionseinheiten(client, kommune=kommune)
    if json_mode:
        _json_ausgeben(
            {
                "kommune": kommune,
                "anzahl": len(einheiten),
                "behoerden": [
                    {"name": eintrag.name, "md": int(eintrag.md)} for eintrag in einheiten
                ],
            }
        )
        return 0
    if not einheiten:
        print("Keine Funktionseinheiten verfügbar.")
        return 0
    zeilen = ["Behörde"]
    for einheit in einheiten:
        zeilen.append(f"{einheit.name} (md={einheit.md})")
    print("\n".join(zeilen))
    return 0


def cmd_anliegen(args: argparse.Namespace, json_mode: bool) -> int:
    url, kommune = _basis(args)
    with Client(url) as client:
        treffer = suche_anliegen(
            client,
            kommune=kommune,
            begriff=args.begriff,
            behoerde=args.behoerde,
        )
    if json_mode:
        _json_ausgeben(
            {
                "anzahl": len(treffer),
                "anliegen": [
                    {
                        "name": eintrag.name,
                        "behoerde": eintrag.behoerde,
                        "md": int(eintrag.md) if eintrag.md.isdigit() else eintrag.md,
                        "cnc_id": int(eintrag.cnc_id),
                    }
                    for eintrag in treffer
                ],
            }
        )
        return 0
    if not treffer:
        print(f'Keine Anliegen zu "{args.begriff}" gefunden.')
        return 0
    for index, eintrag in enumerate(treffer, start=1):
        print(f"{index}) {eintrag.name} [{eintrag.behoerde}]")
    return 0


def cmd_termine(args: argparse.Namespace, json_mode: bool) -> int:
    filter_ = _filter_aus_args(args)
    heute = _heute()
    url, kommune = _basis(args)
    with Client(url) as client:
        anliegen, standort, slots, zeitraum_ab, zeitraum_bis = _termine_abfragen(
            client,
            kommune=kommune,
            args=args,
            filter_=filter_,
            heute=heute,
        )
    gefiltert = _filtere(slots, filter_)
    termine = [_slot_dict(nr, slot) for nr, slot in enumerate(gefiltert, start=1)]
    state = {
        "kommune": kommune,
        "base_url": url,
        "anliegen": {
            "name": anliegen.name,
            "behoerde": anliegen.behoerde,
            "md": anliegen.md,
            "mdt": anliegen.mdt,
            "cnc_id": anliegen.cnc_id,
        },
        "standort": {"name": standort.name, "loc": standort.loc},
        "zeitraum": {
            "ab": formatiere_datum(zeitraum_ab),
            "bis": formatiere_datum(zeitraum_bis),
        },
        "termine": [
            {
                **termin,
                "felder": dict(slot.felder),
            }
            for termin, slot in zip(termine, gefiltert)
        ],
    }
    store.speichere_letzte_termine(state)
    ab_text = formatiere_datum(zeitraum_ab)
    bis_text = formatiere_datum(zeitraum_bis)
    if json_mode:
        _json_ausgeben(
            {
                "anzahl": len(termine),
                "zeitraum": {"ab": ab_text, "bis": bis_text},
                "termine": termine,
            }
        )
        return 0
    if not termine:
        print(
            f'Keine freien Termine für "{anliegen.name}" '
            f"im Zeitraum {ab_text}–{bis_text}."
        )
        return 0
    print(_tabelle_termine(termine))
    return 0


def _profil_holen(args: argparse.Namespace, json_mode: bool) -> dict:
    profil = store.aktuelles_profil()
    if profil:
        return profil
    if _interaktiv(args):
        name = input("Name: ").strip()
        email = input("E-Mail: ").strip()
        telefon = input("Telefon (optional): ").strip()
        if not name or not email:
            raise SourceError(
                4,
                "Name und E-Mail sind erforderlich.",
                "`tevis profil` erneut ausführen.",
            )
        store.speichere_profil(name, email, telefon)
        return {"name": name, "email": email, "telefon": telefon}
    raise SourceError(
        4,
        "Kein Profil hinterlegt.",
        "`tevis profil` ausführen oder TEVIS_NAME/TEVIS_EMAIL setzen.",
    )


def _teile_name(name: str) -> tuple[str, str]:
    teile = name.strip().split(None, 1)
    if not teile:
        return "", ""
    if len(teile) == 1:
        return teile[0], ""
    return teile[0], teile[1]


def cmd_buchen(args: argparse.Namespace, json_mode: bool) -> int:
    state = store.lade_letzte_termine()
    termine = state.get("termine") or []
    if not isinstance(termine, list) or not termine:
        raise SourceError(
            4,
            "Keine letzte Terminliste vorhanden.",
            "Zuerst `tevis termine ANLIEGEN` ausführen.",
        )
    try:
        nummer = int(str(args.nr))
    except (TypeError, ValueError):
        nummer = 0
    if not 1 <= nummer <= len(termine):
        raise UsageError(
            f"NR muss zwischen 1 und {len(termine)} liegen; "
            "erlaubt ist eine Nummer aus der letzten `tevis termine`-Liste."
        )
    termin = termine[nummer - 1]
    anliegen_name = state.get("anliegen", {}).get("name", "Termin")
    standort_name = termin.get("standort", "")
    datum = termin.get("datum", "")
    uhrzeit = termin.get("uhrzeit", "")
    tag = termin.get("wochentag") or wochentag(parse_datum(datum))

    profil = _profil_holen(args, json_mode)

    if not json_mode:
        print(f"Termin: {anliegen_name}")
        print(f"Standort: {standort_name}")
        print(f"Datum: {tag}, {datum}, {uhrzeit} Uhr")
        print(f"Name: {profil['name']}")
        print(f"E-Mail: {profil['email']}")

    termin_json = {
        "nr": nummer,
        "anliegen": anliegen_name,
        "standort": standort_name,
        "datum": datum,
        "wochentag": tag,
        "uhrzeit": uhrzeit,
    }

    interaktiv = _interaktiv(args)
    if not interaktiv and not args.confirm:
        if json_mode:
            _json_ausgeben(
                {"gebucht": False, "termin": termin_json, "vorschau": True}
            )
        else:
            print("Vorschau: Es wurde nichts verbindlich gesendet.")
            print("Zum Buchen im Terminal `tevis buchen NR` ohne --json aufrufen.")
        return 0

    url = state.get("base_url") or _basis(args)[0]
    felder = dict(termin.get("felder") or {})
    if not felder:
        raise SourceError(
            4,
            "Für diesen Termin fehlen die Formularfelder.",
            "`tevis termine ANLIEGEN` erneut ausführen.",
        )
    with Client(str(url)) as client:
        html, _ = client.post(
            "suggest",
            felder,
            folgen=True,
            kontext="Termin öffnen",
            naechster_schritt="`tevis termine ANLIEGEN` erneut ausführen.",
        )
        formular = parse_personalformular(html)
        if formular is None:
            raise SourceError(
                3,
                "Persönliche Daten: Formular nicht gefunden.",
                "Später erneut versuchen; nichts wurde verbindlich gesendet.",
            )
        if interaktiv:
            captcha = input("Sicherheitsabfrage (Ergebnis der Rechenaufgabe): ").strip()
            antwort = input("Termin verbindlich buchen? [j/N] ").strip().lower()
            if antwort not in {"j", "ja", "y", "yes"}:
                print("Abgebrochen – es wurde nichts verbindlich gesendet.")
                return 0
        else:
            captcha = os.environ.get("TEVIS_CAPTCHA", "").strip()

        vorname, nachname = _teile_name(str(profil.get("name", "")))
        daten = dict(formular.felder)
        daten.update(
            {
                "vorname": vorname,
                "nachname": nachname,
                "email": str(profil.get("email", "")),
                "emailCheck": str(profil.get("email", "")),
                "hunangskrukka": "",
                "captcha_code": captcha,
                "submit": "Reservieren",
            }
        )
        antwort_html, _ = client.post(
            formular.action or "personaldata",
            daten,
            folgen=True,
            kontext="Reservierung",
            naechster_schritt="Später erneut versuchen; ggf. Profil prüfen.",
        )
    bestaetigung = (
        "Termin reserviert. Bitte bestätigen Sie den Link in der Bestätigungsmail."
    )
    if not any(
        marker in antwort_html.lower()
        for marker in ("reserviert", "terminübersicht", "schritt 6")
    ):
        raise SourceError(
            3,
            "Reservierung: unerwartete Antwortseite nach dem Absenden.",
            "Bitte in der Bestätigungsmail prüfen und später erneut versuchen.",
        )
    if json_mode:
        _json_ausgeben(
            {"gebucht": True, "termin": termin_json, "bestaetigung": bestaetigung}
        )
    else:
        print(bestaetigung)
    return 0


# ---------------------------------------------------------------------------
# Watch


def _watch_liste(args: argparse.Namespace, json_mode: bool) -> int:
    watches = store.lade_watches()
    if json_mode:
        _json_ausgeben({"anzahl": len(watches), "watches": watches})
        return 0
    if not watches:
        print("Keine Watches angelegt.")
        return 0
    zeilen = ["Nr  Anliegen                       Vor-Datum   Standort"]
    for index, watch in enumerate(watches, start=1):
        zeilen.append(
            f"{index:<3} {watch.get('anliegen', ''):<30} "
            f"{watch.get('vor_datum', ''):<11} {watch.get('standort') or ''}"
        )
    print("\n".join(zeilen))
    return 0


def _watch_entfernen(args: argparse.Namespace, json_mode: bool) -> int:
    watches = store.lade_watches()
    try:
        nummer = int(str(args.wert))
    except (TypeError, ValueError):
        raise UsageError(
            f"Watch-Nummer {args.wert!r} ist ungültig; erlaubt ist eine Zahl aus `tevis watch list`."
        )
    if not 1 <= nummer <= len(watches):
        raise SourceError(
            1,
            f"Watch {nummer} nicht gefunden.",
            "`tevis watch list` zeigt die vorhandenen Watches.",
        )
    watches.pop(nummer - 1)
    store.speichere_watches(watches)
    if json_mode:
        _json_ausgeben({"entfernt": True, "anzahl": len(watches)})
    else:
        print(f"Watch {nummer} entfernt.")
    return 0


def _watch_pruefung(
    watch: dict, *, heute: dt.date
) -> list[dict]:
    optionen = watch.get("optionen") or {}
    args = argparse.Namespace(
        anliegen=watch.get("anliegen"),
        behoerde=optionen.get("behoerde"),
        standort=optionen.get("standort"),
        ab=optionen.get("ab"),
        bis=optionen.get("bis"),
        vor=optionen.get("vor"),
        nach=optionen.get("nach"),
        wochentag=optionen.get("wochentag"),
        limit=optionen.get("limit"),
    )
    filter_ = _filter_aus_args(args)
    if filter_.limit == 20 and optionen.get("limit"):
        filter_.limit = int(optionen["limit"])
    vor_datum = parse_datum(watch["vor_datum"])
    bis_extra = vor_datum
    url = watch.get("base_url") or _basis(args)[0]
    kommune = watch.get("kommune") or "die gewählte Instanz"
    with Client(str(url)) as client:
        anliegen, _standort, slots, _ab, _bis = _termine_abfragen(
            client,
            kommune=kommune,
            args=args,
            filter_=filter_,
            heute=heute,
            bis_extra=bis_extra,
        )
    gefiltert = [
        slot
        for slot in _filtere(slots, filter_)
        if parse_datum(slot.datum) < vor_datum
    ]
    gesehen = set(watch.get("gesehen") or [])
    neu = []
    for slot in gefiltert:
        schluessel = f"{slot.datum} {slot.uhrzeit} {slot.standort}"
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        neu.append(slot)
    watch["gesehen"] = sorted(gesehen)[-200:]
    neu_dicts = [
        {
            "datum": slot.datum,
            "wochentag": wochentag(parse_datum(slot.datum)),
            "uhrzeit": slot.uhrzeit,
            "standort": slot.standort,
            "anliegen": anliegen.name,
        }
        for slot in neu
    ]
    return neu_dicts


def _watch_add(args: argparse.Namespace, json_mode: bool) -> int:
    if not args.wert:
        raise UsageError("`tevis watch add ANLIEGEN --vor-datum TT.MM.JJJJ` braucht ein Anliegen.")
    if not args.vor_datum:
        raise UsageError(
            "`tevis watch add` braucht --vor-datum TT.MM.JJJJ."
        )
    try:
        vor_datum = parse_datum(args.vor_datum)
    except ValueError:
        raise UsageError(
            f"--vor-datum: ungültiges Datum {args.vor_datum!r}; erlaubt TT.MM.JJJJ."
        )
    args.anliegen = args.wert
    filter_ = _filter_aus_args(args)
    heute = _heute()
    url, kommune = _basis(args)
    with Client(url) as client:
        anliegen, standort, slots, zeitraum_ab, zeitraum_bis = _termine_abfragen(
            client,
            kommune=kommune,
            args=args,
            filter_=filter_,
            heute=heute,
            bis_extra=vor_datum,
        )
    gefiltert = [
        slot
        for slot in _filtere(slots, _mit_bis(filter_, vor_datum))
        if parse_datum(slot.datum) < vor_datum
    ]
    frueher = [
        {
            "datum": slot.datum,
            "wochentag": wochentag(parse_datum(slot.datum)),
            "uhrzeit": slot.uhrzeit,
            "standort": slot.standort,
            "anliegen": anliegen.name,
        }
        for slot in gefiltert
    ]
    watches = store.lade_watches()
    watches.append(
        {
            "anliegen": args.anliegen,
            "vor_datum": formatiere_datum(vor_datum),
            "kommune": kommune,
            "base_url": url,
            "standort": standort.name,
            "optionen": {
                "behoerde": getattr(args, "behoerde", None),
                "standort": getattr(args, "standort", None),
                "ab": getattr(args, "ab", None),
                "bis": getattr(args, "bis", None),
                "vor": getattr(args, "vor", None),
                "nach": getattr(args, "nach", None),
                "wochentag": getattr(args, "wochentag", None),
                "limit": getattr(args, "limit", None),
            },
            "gesehen": sorted(
                f"{slot.datum} {slot.uhrzeit} {slot.standort}" for slot in gefiltert
            ),
        }
    )
    store.speichere_watches(watches)
    if json_mode:
        _json_ausgeben({"anzahl": len(frueher), "frueher": frueher})
        return 0
    if not frueher:
        print("Keine neuen früheren Termine.")
        return 0
    print("Frühere freie Termine:")
    for eintrag in frueher:
        print(
            f"{eintrag['datum']} {eintrag['wochentag']} {eintrag['uhrzeit']} "
            f"{eintrag['standort']}"
        )
    return 0


def _mit_bis(filter_: Filter, bis: dt.date) -> Filter:
    return Filter(
        ab=filter_.ab,
        bis=filter_.bis or bis,
        vor=filter_.vor,
        nach=filter_.nach,
        wochentage=filter_.wochentage,
        limit=max(filter_.limit, 200),
        standort=filter_.standort,
    )


def _watch_pruefen(args: argparse.Namespace, json_mode: bool) -> int:
    watches = store.lade_watches()
    heute = _heute()

    def durchlauf() -> tuple[list[dict], list[dict]]:
        alle: list[dict] = []
        for watch in watches:
            neue = _watch_pruefung(watch, heute=heute)
            for eintrag in neue:
                eintrag["watch"] = watch.get("anliegen", "")
            alle.extend(neue)
        store.speichere_watches(watches)
        return alle, watches

    if args.einmal:
        neue, _ = durchlauf()
        if json_mode:
            _json_ausgeben({"anzahl": len(neue), "frueher": neue})
            return 0
        if not neue:
            print("Keine neuen früheren Termine.")
            return 0
        print("Neue frühere Termine:")
        for eintrag in neue:
            print(
                f"{eintrag['datum']} {eintrag['wochentag']} {eintrag['uhrzeit']} "
                f"{eintrag['standort']} [{eintrag.get('watch', '')}]"
            )
        return 0

    intervall = max(300, int(os.environ.get("TEVIS_WATCH_INTERVALL", "300") or 300))
    while True:
        neue, _ = durchlauf()
        if json_mode:
            _json_ausgeben({"anzahl": len(neue), "frueher": neue})
        elif neue:
            for eintrag in neue:
                print(
                    f"Frei: {eintrag['datum']} {eintrag['uhrzeit']} "
                    f"{eintrag['standort']}"
                )
        else:
            print("Keine neuen früheren Termine.")
        sys.stdout.flush()
        time.sleep(intervall)


def cmd_watch(args: argparse.Namespace, json_mode: bool) -> int:
    aktion = getattr(args, "aktion", None)
    if aktion == "list":
        return _watch_liste(args, json_mode)
    if aktion == "remove":
        return _watch_entfernen(args, json_mode)
    if aktion == "add":
        return _watch_add(args, json_mode)
    return _watch_pruefen(args, json_mode)


def cmd_profil(args: argparse.Namespace, json_mode: bool) -> int:
    if args.loeschen:
        store.loesche_profil()
        if json_mode:
            _json_ausgeben({"geloescht": True})
        else:
            print("Profil gelöscht.")
        return 0
    if _interaktiv(args):
        name = input("Name: ").strip()
        email = input("E-Mail: ").strip()
        telefon = input("Telefon (optional): ").strip()
        if not name or not email:
            raise SourceError(
                4,
                "Name und E-Mail sind erforderlich.",
                "`tevis profil` erneut ausführen.",
            )
        store.speichere_profil(name, email, telefon)
    else:
        profil = store.aktuelles_profil()
        if not profil:
            raise SourceError(
                4,
                "Kein Profil und keine TEVIS_NAME/TEVIS_EMAIL gesetzt.",
                "`tevis profil` interaktiv ausführen oder TEVIS_NAME/TEVIS_EMAIL setzen.",
            )
        name = str(profil.get("name", ""))
        email = str(profil.get("email", ""))
        telefon = str(profil.get("telefon", ""))
        if not store.lade_profil().get("name"):
            store.speichere_profil(name, email, telefon)
    pfad = str(store.profil_datei())
    if json_mode:
        _json_ausgeben(
            {
                "name": name,
                "email": email,
                "telefon": telefon,
                "gespeichert": True,
                "pfad": pfad,
            }
        )
    else:
        print("Profil gespeichert: ~/.config/tevis-cli/profil")
    return 0


# ---------------------------------------------------------------------------
# Einstieg


def _dispatch(args: argparse.Namespace, json_mode: bool) -> int:
    befehl = getattr(args, "befehl", None)
    if befehl == "kommunen":
        return cmd_kommunen(args, json_mode)
    if befehl == "kommune":
        return cmd_kommune(args, json_mode)
    if befehl == "behoerden":
        return cmd_behoerden(args, json_mode)
    if befehl == "anliegen":
        return cmd_anliegen(args, json_mode)
    if befehl == "termine":
        return cmd_termine(args, json_mode)
    if befehl == "buchen":
        return cmd_buchen(args, json_mode)
    if befehl == "watch":
        return cmd_watch(args, json_mode)
    if befehl == "profil":
        return cmd_profil(args, json_mode)
    raise UsageError(
        "Unbekanntes Unterkommando. `tevis --help` zeigt alle Befehle."
    )


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    frueh_json = "--json" in argv or not sys.stdout.isatty()
    try:
        args = baue_parser().parse_args(argv)
    except UsageError as fehler:
        return _fehler_ausgeben(
            frueh_json,
            2,
            str(fehler),
            "`tevis --help` zeigt die erlaubten Argumente.",
        )
    except SystemExit:
        raise
    json_mode = _ist_json(args)
    try:
        return _dispatch(args, json_mode)
    except UsageError as fehler:
        return _fehler_ausgeben(
            json_mode,
            2,
            str(fehler),
            "`tevis --help` zeigt die erlaubten Argumente.",
        )
    except SourceError as fehler:
        return _fehler_ausgeben(
            json_mode, fehler.code, fehler.message, fehler.next_step
        )
    except KeyboardInterrupt:
        return _fehler_ausgeben(
            json_mode, 130, "Abgebrochen.", "Es wurde nichts verbindlich gesendet."
        )
    except EOFError:
        return _fehler_ausgeben(
            json_mode, 1, "Eingabe beendet.", "Befehl erneut ausführen."
        )
    except BrokenPipeError:
        return 1
    except Exception as fehler:  # noqa: BLE001 - nie Traceback im Terminal
        return _fehler_ausgeben(
            json_mode,
            3,
            f"Unerwarteter Fehler: {fehler.__class__.__name__}: {fehler}",
            "Später erneut versuchen; mit `tevis --help` die Argumente prüfen.",
        )


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
