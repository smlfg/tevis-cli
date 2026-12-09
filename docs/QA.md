# Pflicht-QA: tevis

- Datum: 09.12.2026
- Version/Commit: `tevis 0.1.0`, getesteter Stand `d87793a`
- Installation: `pipx install git+https://github.com/smlfg/tevis-cli`
  (Protokoll `scratch/qa/pipx-install.log`); alle Aufrufe über
  `PATH=$PWD/scratch/pipx/bin:$PATH`, nicht aus `scratch/venv`.
- Installierter Code stimmt mit dem Arbeitsbaum (`d87793a`) überein
  (Hashvergleich der Module).
- Live-Quelle: `https://tevis.ekom21.de/fra/` (Airlock-WAF, zeitweise 400).
- Schreibende Aktion live: **nicht** ausgeführt. `buchen` nur mit `N` und
  gegen den Fake-Server mit `j` (Schritt 5/6 nie echt abgesendet).

## Ergebnis

**38 von 41 Prüfungen OK, 3 FAIL (offen).**
`pytest -q`: 86 passed.

## Prüfungen

| Nr | Prüfung | Befehl (gekürzt) | Erwartet | Ergebnis | Beleg (gekürzt) |
|---|---|---|---|---|---|
| 1 | Frische pipx-Installation | `pipx install git+…/tevis-cli` | `tevis` installiert | OK | `installed package tevis-cli 0.1.0` |
| 2 | Installierter Stand = HEAD | Hashvergleich `site-packages/tevis` | identisch | OK | alle Module `MATCH` |
| 3 | Console-Script über PATH | `tevis --version` | `tevis 0.1.0`, Exit 0 | OK | `tevis 0.1.0` |
| 4 | Testsuite | `pytest -q` | grün | OK | `86 passed` |
| 5 | Schnellstart: Kommune | `tevis kommune Frankfurt` (pty/Fake) | Standard gesetzt | OK | `Standard-Kommune: Frankfurt am Main` |
| 6 | Schnellstart: Behörden | `tevis behoerden` (pty/Fake) | Liste | OK | 7 Einheiten, Exit 0 |
| 7 | Schnellstart: Anliegen | `tevis anliegen Personalausweis` | Treffer | OK | 2 Treffer, Exit 0 |
| 8 | Schnellstart: Termine | `tevis termine Personalausweis --vor 10:00` (pty/Fake) | Tabelle, alles < 10:00 | OK | 5 Zeilen, 07:30–09:55 |
| 9 | Schnellstart: Profil | `tevis profil` (pty) | interaktiv, EOF sauber | OK | `Name: E-Mail: Telefon …`, Exit 0 |
| 10 | Buchen `N` | `tevis buchen 1` → `N` | nichts gesendet | OK | `Abgebrochen – es wurde nichts verbindlich gesendet.` |
| 11 | Buchen `j` (Fake) | `tevis buchen 1` → `j` | alle Formsteps | OK | `Termin reserviert.`, alle formsteps gesendet |
| 12 | Filter `--vor`/`--nach` | Fake, 36er-Suite | kein Treffer verletzt Filter | OK | 0 FAIL |
| 13 | Filter `--wochentag` | Fake (`fr`, `Mo,Di`) | nur passende Tage | OK | 0 FAIL |
| 14 | Filter `--ab`/`--bis` | Fake | nur im Zeitraum | OK | 0 FAIL |
| 15 | Filter + `--limit`, Folgewoche | Fake `--bis 31.12.2026 --limit 10` | 10 eindeutige, Folgewoche | OK | inkl. `21.12.2026` |
| 16 | Filter `--standort` (Fake) | Fake `--standort Harheim` | nur Harheim | OK | 3 Treffer, 0 FAIL |
| 17 | Kombinierte Filter | Fake | Filter vor Limit | OK | 3 Treffer |
| 18 | Ungültige Filterwerte | `--vor 25:00`, `--wochentag xx`, `--ab 31.02.2026`, `--limit 0` | Exit 2 + erlaubte Werte | OK | erlaubte Werte genannt |
| 19 | Namensauflösung Umlaute/Tippvarianten | `anliegen personalausweis`, `--behoerde buergeramt`, `kommune Lüneburg`/`lueneburg` | Treffer | OK | Fake + live, 0 FAIL |
| 20 | Ausdrückliche Leermeldung | Fake `--ab 28.12.2026 --bis 10.01.2027` | Exit 0, `anzahl` 0 | OK | `anzahl: 0` |
| 21 | Unbekannt ≠ leer | Fake `anliegen Zimmerbestuhlung`, `behoerde Fischamt` | Exit 1 | OK | Exit 1, nächster Schritt |
| 22 | JSON vor/nach Unterkommando | `tevis --json anliegen …`, `tevis anliegen … --json` | je ein JSON-Objekt | OK | beide parsebar |
| 23 | Netzfehler falsche URL | `TEVIS_BASE_URL=http://127.0.0.1:9/ tevis behoerden` | Exit 3, nächster Schritt, kein Traceback | OK | `Connection refused`, Exit 3 |
| 24 | Buchen-Vorschau/ungültig | `tevis buchen 1` ohne TTY; `… 99`; ohne Liste | Vorschau, Exit 2, Exit 4 | OK | `gebucht:false`, Exit 2/4 |
| 25 | Watch-Zyklus | `watch add/list/--einmal/remove` | korrekt, remove idempotent | OK | add/list/einmal OK, 2. remove Exit 1 |
| 26 | Live Behörden | `tevis behoerden` | Frankfurt-Einheiten | OK | 7 Einheiten, u. a. `Bürgeramt Frankfurt (md=13)` |
| 27 | Live Anliegen | `tevis anliegen Personalausweis` | Treffer | OK | 3 Treffer, `cnc_id` 5890/5891/5896 |
| 28 | Live Behörde ohne Umlaut | `tevis anliegen Pass --behoerde buergeramt` | Treffer | OK | 4 Treffer, Exit 0 |
| 29 | Live `--vor` über alle Treffer | `tevis termine Personalausweis --vor 10:00` | alle Zeiten < 10:00, Wochentag/Sortierung korrekt | OK | 20 Treffer 07:30–09:55 |
| 30 | Live `--wochentag`+`--nach` | `… --wochentag fr --nach 09:00 --limit 10` | nur Fr, ≥ 09:00 | OK | 10 Treffer, alle korrekt |
| 31 | Live `--ab`/`--bis` | `… --ab 15.12.2026 --bis 15.12.2026 --limit 5` | nur 15.12. | OK | 5 Treffer, alle 15.12. |
| 32 | Live `--limit` | `… --limit 3` | 3 eindeutige, sortiert | OK | 3 Treffer |
| 33 | Live-Standort in der Trefferliste | `tevis termine Personalausweis --limit 3` | plausibler Standort, z. B. `Bürgeramt Zentrale` | **FAIL** | Spalte zeigt `gewählt: ";` statt Standort |
| 34 | Live `--standort`-Filter | `… --standort "Bürgeramt Zentrale" --limit 3` | Treffer am Standort | **FAIL** | `anzahl: 0` trotz 269 vorhandener Slots (Exit 0) |
| 35 | WAF-400 ist kein leeres Ergebnis | mehrere Live-Läufe | Exit 3 + „später erneut“ | OK | `Airlock-WAF … kein leeres Ergebnis`, Exit 3 |
| 36 | Live `--url` andere Kommune | `tevis behoerden --url …/dar/` | richtiger Ort/Name | **FAIL** | mit Standard Frankfurt: `kommune: Frankfurt am Main`, Namen `Ausländerwesen Frankfurt`; frisch: `Ausländerwesen` + `die gewählte Instanz` |
| 37 | Live Kommunen-Umlaut | `tevis kommunen lueneburg`, `tevis kommune Lüneburg` | 1 Treffer, gesetzt | OK | `Landkreis Lüneburg` |
| 38 | `--help`/`--version` | `tevis --help`, `--version`, `termine --help` | Exit 0 | OK | Exit 0 |
| 39 | Text statt JSON im TTY | pty-Läufe gegen Fake | lesbare Tabelle | OK | Tabelle `Nr Datum … Standort` |
| 40 | Fehler nennen nächsten Schritt | ungültige Werte, Netzfehler | Hinweis, kein Traceback | OK | `Nächster Schritt: …` |
| 41 | EOF/Strg+D | `script -qc "tevis profil"` mit EOF | sauberer Abbruch | OK | `Fehler: Eingabe beendet.`, Exit 1 |

## Offene FAILs

1. **Live-Standort falsch geparst (Nr. 33/34).**
   `parse_suggest` liest „Standort“ aus dem JavaScript-Text
   `Sie haben folgenden Standort gewählt:` statt aus dem Infobox-Feld
   `<span class='infobox_text'>Standort</span> … >Bürgeramt Zentrale, Zeil 3…`.
   Folge: Die Spalte `Standort` zeigt `gewählt: ";`, und `--standort
   "Bürgeramt Zentrale"` filtert alle echten Slots weg und meldet fälschlich
   `anzahl: 0` bei Exit 0. Beleg: `scratch/qa/live-probe2.log`,
   `scratch/qa/live-suggest.html`, `scratch/qa/live-standort-filter.log`.
   Reproduktion: `tevis termine Personalausweis --standort "Bürgeramt Zentrale" --url https://tevis.ekom21.de/fra/`.
2. **`--url` einer anderen Kommune erbt den Standard-Kommunennamen (Nr. 36).**
   `_basis()` liefert immer `store.standard_kommune()`; dadurch erscheinen bei
   `--url https://tevis.ekom21.de/dar/` die Darmstädter Einheiten als
   `Ausländerwesen Frankfurt` und `kommune: Frankfurt am Main`. Ohne
   Standard-Kommune lauten sie korrekt `Ausländerwesen`/`die gewählte Instanz`.
   Beleg: `scratch/qa/live-semantic.log`.
3. **QA-Gesamtergebnis daher nicht grün.** Nach Workflow Schritt 6 gehen die
   FAILs zurück an die Entwicklung (Schritt 4); das Gate wurde nicht
   aufgeweicht.

## Nicht durchgeführt

- Keine echte Buchung, kein Absenden von Schritt 5/6 an die Behörde.
- Keine Logins (TEVIS braucht keinen), keine Schreibzugriffe auf echte Konten.
- Keine Massenabfragen; Live-Aufrufe sequenziell, WAF-Retry wie spezifiziert.
