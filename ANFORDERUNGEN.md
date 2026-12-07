# Anforderungen: tevis

## Zweck

`tevis` ist ein inoffizielles Kommandozeilenwerkzeug für den
TEVIS-Terminservice (Kommunix) von ekom21 und kompatiblen Instanzen. Menschen
und Agenten finden damit Kommunen, Behörden, Anliegen und freie Termine und
können einen Termin verbindlich reservieren. Das Werkzeug ist nicht mit TEVIS,
Kommunix, ekom21 oder einer Kommune verbunden.

TEVIS kennt kein Konto und keinen Login. Persönliche Daten bleiben lokal in
einem Profil und werden erst beim verbindlichen Reservierungsschritt an die
Behörde gesendet.

## Nutzer-Aufgaben

1. **Kommune wählen.** Eine Kommune per Stadtnamen statt per Kürzel auswählen
   und als Standard setzen (`tevis kommune Frankfurt`).
2. **Behörde und Anliegen per Name finden.** Die Funktionseinheiten einer
   Kommune auflisten und Anliegen mit Teiltreffern und umlautunabhängiger Suche
   finden (`tevis behoerden`, `tevis anliegen Personalausweis`).
3. **Freie Termine finden und filtern.** Die nächsten freien Termine anzeigen
   und clientseitig nach Zeitraum, Uhrzeit, Wochentag und Standort filtern
   (`tevis termine Personalausweis --vor 10:00`). Folgewochen werden
   nachgeladen, bis das Limit oder `--bis` erreicht ist.
4. **Termin verbindlich buchen.** Einen Termin aus der letzten Liste mit
   Zusammenfassung und `[j/N]` bestätigen; ohne Bestätigung wird nichts
   verbindlich gesendet (`tevis buchen 1`).
5. **Auf frühere Termine warten.** Einen Watch für ein Anliegen anlegen, der
   später frei werdende frühere Termine meldet (`tevis watch add`,
   `tevis watch`, `tevis watch list`, `tevis watch remove`).
6. **Profil lokal hinterlegen.** Name, E-Mail und optional Telefon interaktiv
   speichern, statt ein Konto anzulegen (`tevis profil`).

## Nachfrage

Stand: 07.12.2026.

- **Paketquellen:** `tevis`, `tevis-cli` und `buergeramt` liefern auf PyPI
  HTTP 404. npm `buergeramt` hat 0 Pakete. GitHub-Suche nach `tevis cli`,
  `tevis mcp`, `buergeramt mcp` und `bürgeramt mcp` liefert 0 Treffer.
  Ergebnis: 0 bestehende CLI, 0 bestehender MCP-Server.
- **Belege für die Terminnot bei Behörden (GitHub, Push-Datum):**
  - `All-About-Berlin/burgeramt-appointments` ★296 (Push 09.11.2026)
  - `dryewo/buergeramt-sniper` ★102
  - `similicious/berlin-buergeramt-bot` ★70
  - `chialunwu/berlin-termin-bot` ★52
  - `jakubwaller/buergerwecker` ★15, buergerwecker.de, Mail-Alarm für
    Bürgeramt/Ausländerbehörde (Push 30.11.2026)
  - `Popkornium18/hannover-buergeramt-bot` ★5
  - `raphaelbauer/potsdam_buergeramt_termin_crawler`
  - `yashpotdar-py/visa-checking-tool`, ekom21-Frankfurt-Monitor (10/2026)
  - `LycheeAPPF/kennzeichen-bot` (05/2026)
- **Lücke:** Die vorhandenen Projekte sind fast ausschließlich
  stadt-spezifische Einzel-Bots (überwiegend Berlin mit eigenem System). Es
  gibt nichts installierbares für das verbreitete TEVIS-System und keinen
  MCP-Server. `tevis` schließt diese Lücke mit einer installierbaren CLI für
  TEVIS-Instanzen und einer stabilen, maschinenlesbaren Schnittstelle.

## Datenquelle

- Standard-Instanz Frankfurt am Main: `https://tevis.ekom21.de/fra/`.
- TEVIS ist ein HTML-Formularablauf mit sechs Schritten:
  1. Funktionseinheit (Behörde) wählen,
  2. Anliegen wählen,
  3. Standort wählen,
  4. Terminvorschläge/Kalender,
  5. persönliche Daten,
  6. Bestätigung.
- Weitere geprüfte Instanzen (07.12.2026, HTTP 200 und „Schritt 1 von 6“):
  `dar`, `stdar`, `ttz`, `etd`, `ek21`, `offkul`, `hbe` unter
  `https://tevis.ekom21.de/<kürzel>/` sowie
  `landkreis-lueneburg.termine-reservieren.online`,
  `vg-konz.termine-reservieren.online` und
  `stadt-oranienburg.termine-reservieren.online`.
- Die Kommune-zu-Basis-URL-Tabelle wird im Paket hinterlegt. Jede beliebige
  TEVIS-kompatible Basis-URL ist zusätzlich über `--url` und `TEVIS_BASE_URL`
  nutzbar.
- Verbindungen nutzen eine Cookie-Sitzung, einen ehrlichen User-Agent mit
  Repo-URL und höchstens eine Anfrage pro Sekunde.

## Grenzen

- **Inoffiziell.** Keine Verbindung zu TEVIS, Kommunix, ekom21 oder Kommunen;
  keine Zusage auf Verfügbarkeit oder Vollständigkeit.
- **Live nur lesend erkundet.** Die Schritte 1 bis 5 wurden am 07.12.2026
  lesend bis zur Anzeige des Personalformulars erkundet. Das Absenden von
  Schritt 5/6 wurde live nie ausgeführt und ist synthetisch nachgebaut.
- **Kein Login, keine Kontoanlage.** TEVIS braucht keinen Account. Es gibt
  bewusst keinen `login`-Befehl. `tevis profil` speichert lokal
  (`~/.config/tevis-cli/profil`, Ordner 0700, Datei 0600).
- **Nur eigene echte Anliegen buchen.** Keine Reservierung auf Vorrat, keine
  Massenabfragen. Ein Watch fragt höchstens alle fünf Minuten.
- **Leere Liste ist eine Behauptung.** „Keine freien Termine“ wird nur
  gemeldet, wenn die Quelle das ausdrücklich sagt. WAF-/400-Fehler,
  Sitzungsablauf oder unbekannte Seiten sind Fehler mit nächstem Schritt.
- **WAF.** Die Airlock-WAF antwortet intermittierend mit 303/400-Fehlerseiten.
  Das Werkzeug wiederholt solche Anfragen begrenzt und endet danach mit einem
  temporären Fehler, nie mit einer leeren Trefferliste.
- **Schreibende Aktion.** `tevis buchen` ist eine echte Buchung. Im TTY ist
  die Bestätigung `[j/N]` Pflicht; `--confirm` ist nur für Agenten.
- **Keine personenbezogenen Daten im Repo.** Beispiele und Fixtures nutzen
  `example.invalid`; Logs enthalten keine Profildaten.
