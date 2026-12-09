"""Parser für die TEVIS-HTML-Seiten (nur Standardbibliothek)."""

from __future__ import annotations

import html as html_mod
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser


@dataclass
class Funktionseinheit:
    name: str
    md: str


@dataclass
class Anliegen:
    name: str
    cnc_id: str
    behoerde: str = ""
    md: str = ""
    mdt: str = ""


@dataclass
class Standort:
    name: str
    loc: str
    gps_lat: str = ""
    gps_long: str = ""


@dataclass
class Slot:
    datum: str
    uhrzeit: str
    standort: str
    felder: dict[str, str] = field(default_factory=dict)


@dataclass
class SuggestSeite:
    slots: list[Slot] = field(default_factory=list)
    standort: str = ""
    loc: str = ""
    mdt: str = ""
    cnc_ids: list[str] = field(default_factory=list)
    date_from: str = ""
    date_to: str = ""
    leer: bool = False


@dataclass
class PersonalFormular:
    action: str
    felder: dict[str, str]


def _attrs(roh: str) -> dict[str, str]:
    ergebnis: dict[str, str] = {}
    for name, wert in re.findall(
        r'([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*"([^"]*)"', roh
    ):
        ergebnis[name.lower()] = html_mod.unescape(wert)
    for name, wert in re.findall(
        r"([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*'([^']*)'", roh
    ):
        ergebnis.setdefault(name.lower(), html_mod.unescape(wert))
    return ergebnis


def _input_felder(html: str, form: str | None = None) -> dict[str, str]:
    quelle = form if form is not None else html
    felder: dict[str, str] = {}
    for roh in re.findall(r"<input\b[^>]*>", quelle, re.I | re.S):
        attribute = _attrs(roh)
        name = attribute.get("name", "").strip()
        if name:
            felder[name] = attribute.get("value", "")
    return felder


def _sichtbarer_text(html: str) -> str:
    return html_mod.unescape(re.sub(r"<[^>]+>", " ", html))


class _StartParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.einheiten: list[Funktionseinheit] = []
        self._knopf: dict[str, str] | None = None
        self._text: list[str] = []

    def _ergaenze(self, attrs: dict[str, str], text: str) -> None:
        md = ""
        for quelle in (attrs.get("onclick", ""), attrs.get("href", "")):
            treffer = re.search(r"select2\?[^'\"]*?\bmd=(\d+)", quelle)
            if treffer:
                md = treffer.group(1)
                break
        if not md:
            return
        name = attrs.get("name", "").strip() or text.strip()
        if not name:
            return
        if any(eintrag.md == md for eintrag in self.einheiten):
            return
        self.einheiten.append(Funktionseinheit(name=name, md=md))

    def handle_starttag(self, tag: str, attrs) -> None:
        attribute = {name.lower(): (wert or "") for name, wert in attrs}
        if tag in {"button", "a"}:
            self._knopf = attribute
            self._text = []
            if tag == "a":
                self._ergaenze(attribute, "")
                self._knopf = None

    def handle_data(self, data: str) -> None:
        if self._knopf is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "button" and self._knopf is not None:
            self._ergaenze(self._knopf, " ".join(self._text))
            self._knopf = None
            self._text = []


def parse_funktionseinheiten(html: str) -> list[Funktionseinheit]:
    parser = _StartParser()
    try:
        parser.feed(html)
    except Exception:  # noqa: BLE001 - defektes HTML
        pass
    return parser.einheiten


class _Select2Parser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hidden: dict[str, str] = {}
        self.anliegen: list[Anliegen] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag != "input":
            return
        attribute = {name.lower(): (wert or "") for name, wert in attrs}
        name = attribute.get("name", "").strip()
        if not name:
            return
        typ = attribute.get("type", "text").lower()
        if typ == "hidden":
            self.hidden[name] = attribute.get("value", "")
            return
        treffer = re.fullmatch(r"cnc-(\d+)", name)
        if treffer:
            cnc_name = (
                attribute.get("data-tevis-cncname", "").strip()
                or attribute.get("value", "").strip()
            )
            if cnc_name and cnc_name != "1":
                self.anliegen.append(Anliegen(name=cnc_name, cnc_id=treffer.group(1)))


def parse_anliegen(html: str) -> tuple[list[Anliegen], dict[str, str]]:
    parser = _Select2Parser()
    try:
        parser.feed(html)
    except Exception:  # noqa: BLE001
        pass
    return parser.anliegen, parser.hidden


def parse_standorte(html: str) -> list[Standort]:
    standorte: list[Standort] = []
    for treffer in re.finditer(
        r"<h3[^>]*>(.*?)</h3>(.*?)(?=<h3|\Z)", html, re.I | re.S
    ):
        titel = _sichtbarer_text(treffer.group(1))
        titel = re.sub(r"\s+", " ", titel).strip()
        name_treffer = re.match(r"^\s*\d+\s*:\s*(.*?)\s*,\s*Termine ab", titel)
        if not name_treffer:
            continue
        block = treffer.group(2)
        felder = _input_felder(block)
        loc = felder.get("loc", "")
        if not loc:
            continue
        standorte.append(
            Standort(
                name=name_treffer.group(1).strip(),
                loc=loc,
                gps_lat=felder.get("gps_lat", ""),
                gps_long=felder.get("gps_long", ""),
            )
        )
    return standorte


def _standort_aus_infobox(html: str) -> str:
    """Standort aus dem Infobox-Feld ``Standort`` lesen (nicht aus JS-Texten)."""
    treffer = re.search(
        r"<span[^>]*class=['\"][^'\"]*infobox_text[^'\"]*['\"][^>]*>\s*"
        r"Standort\s*</span>\s*</dt>\s*<dd\b[^>]*>(.*?)</dd>",
        html,
        re.I | re.S,
    )
    if not treffer:
        return ""
    text = re.sub(r"\s+", " ", _sichtbarer_text(treffer.group(1))).strip()
    return text.split(",", 1)[0].strip()


def _datum_aus_header(block: str) -> str:
    treffer = list(
        re.finditer(
            r"<h3[^>]*(?:title=\"(\d{2}\.\d{2}\.\d{4})\")?[^>]*>(.*?)</h3>",
            block,
            re.I | re.S,
        )
    )
    if not treffer:
        return ""
    letzter = treffer[-1]
    if letzter.group(1):
        return letzter.group(1)
    text = _sichtbarer_text(letzter.group(2))
    datum = re.search(r"\d{2}\.\d{2}\.\d{4}", text)
    return datum.group(0) if datum else ""


def _datum_aus_feldern(felder: dict[str, str]) -> str:
    roh = felder.get("date", "")
    if re.fullmatch(r"\d{8}", roh):
        return f"{roh[6:8]}.{roh[4:6]}.{roh[0:4]}"
    return ""


def _uhrzeit(titel: str, felder: dict[str, str]) -> str:
    treffer = re.search(r"(\d{1,2}:\d{2})", titel)
    if treffer:
        stunde, minute = treffer.group(1).split(":")
        return f"{int(stunde):02d}:{minute}"
    return ""


def parse_suggest(html: str) -> SuggestSeite:
    seite = SuggestSeite()
    nieder = html.lower()
    seite.leer = (
        "keine zeiten verfügbar" in nieder
        or "kein freier termin verfügbar" in nieder
    )

    seite.standort = _standort_aus_infobox(html)
    if not seite.standort:
        standort_treffer = re.search(
            r"Standort\s+(.*?)(?:,|\s*<br|\s*</p|\n)", html, re.I | re.S
        )
        if standort_treffer:
            seite.standort = re.sub(
                r"\s+", " ", _sichtbarer_text(standort_treffer.group(1))
            ).strip()

    filter_form = re.search(
        r'<form[^>]*id="suggest_filter_form"[^>]*>(.*?)</form>', html, re.I | re.S
    )
    if filter_form:
        felder = _input_felder(filter_form.group(1))
        seite.loc = felder.get("loc", "")
        seite.mdt = felder.get("mdt", "")
        seite.cnc_ids = [
            name[4:] for name in felder if re.fullmatch(r"cnc-\d+", name)
        ]
        seite.date_from = felder.get("filter_date_from", "")
        seite.date_to = felder.get("filter_date_to", "")

    teile = re.split(
        r'(<form\b[^>]*class="[^"]*suggestion_form[^"]*"[^>]*>.*?</form>)',
        html,
        flags=re.I | re.S,
    )
    aktuelles_datum = ""
    for teil in teile:
        if re.match(r"<form\b", teil, re.I):
            felder = _input_felder(teil)
            datum = aktuelles_datum or _datum_aus_feldern(felder)
            titel_treffer = re.search(r"<button[^>]*title=\"([^\"]*)\"", teil, re.I)
            titel = titel_treffer.group(1) if titel_treffer else ""
            uhrzeit = _uhrzeit(titel, felder)
            if not datum or not uhrzeit:
                continue
            seite.slots.append(
                Slot(
                    datum=datum,
                    uhrzeit=uhrzeit,
                    standort=seite.standort,
                    felder=felder,
                )
            )
        else:
            datum = _datum_aus_header(teil)
            if datum:
                aktuelles_datum = datum
    return seite


def parse_personalformular(html: str) -> PersonalFormular | None:
    for treffer in re.finditer(r"<form\b([^>]*)>(.*?)</form>", html, re.I | re.S):
        attribute = _attrs(treffer.group(1))
        action = attribute.get("action", "")
        if "personaldata" not in action.lower():
            continue
        felder = _input_felder(treffer.group(2))
        return PersonalFormular(action=action, felder=felder)
    return None


def enthaelt(html: str, *marker: str) -> bool:
    nieder = html_mod.unescape(html).lower()
    return any(marker.lower() in nieder for marker in marker)
