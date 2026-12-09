"""Parser-Tests für die Standort-Ermittlung auf Terminvorschlagsseiten."""

from __future__ import annotations

from pathlib import Path

from tevis.parse import parse_suggest

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "ux"


def test_standort_kommt_aus_infobox_nicht_aus_javascript() -> None:
    html = """
    <script>
      modalContent += "<h3>Sie haben folgenden Standort gewählt:</h3>";
    </script>
    <dl class="infobox">
      <dt><span class='infobox_text'>Standort</span></dt>
      <dd class=''><span class='cnw_skip_translation'>Bürgeramt Zentrale,
        Zeil 3, 60313 Frankfurt am Main</span></dd>
      <dt><span class='infobox_text'>Termin</span></dt>
      <dd><span class='visuallyhidden'>noch nicht gesetzt</span></dd>
    </dl>
    """

    seite = parse_suggest(html)

    assert seite.standort == "Bürgeramt Zentrale"


def test_standort_fallback_aus_uebersichtstext() -> None:
    seite = parse_suggest((FIXTURES / "suggest.html").read_text(encoding="utf-8"))

    assert seite.standort == "Bürgeramt Zentrale"
