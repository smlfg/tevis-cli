# Schnittstelle: tevis

Kommandozeilenwerkzeug `tevis` für den TEVIS-Terminservice. Diese Datei ist der
verbindliche Vertrag für Argumente, Flags, Ausgabeformate und Exit-Codes.

## Aufruf

```text
tevis [--json] [--url URL] [--version] <unterkommando> [argumente] [optionen]
```

Globale Optionen:

| Option | Bedeutung |
|---|---|
| `--json` | Genau ein JSON-Objekt auf stdout. Gilt vor **und** nach dem Unterkommando (`tevis --json termine …` und `tevis termine … --json`). In Unterparsern mit `default=argparse.SUPPRESS`, damit der globale Wert nicht überschrieben wird. |
| `--url URL` | Überschreibt die Basis-URL der TEVIS-Instanz für diesen Aufruf. Beliebige TEVIS-kompatible Instanz. |
| `--version` | Version ausgeben, Exit 0. |
| `--help` | Hilfe ausgeben, Exit 0; auch für jedes Unterkommando. |

Ohne TTY oder mit `--json` wird JSON ausgegeben, sonst eine lesbare
Terminalausgabe. Prompts und Fortschritt gehen nach stderr, damit stdout im
JSON-Modus sauber bleibt. Fehler nennen den nächsten Schritt und erzeugen nie
einen Traceback (auch nicht bei Strg+C oder EOF).

## Unterkommandos

### `tevis kommunen [NAME]`

Listet die im Paket hinterlegte Kommune-zu-Basis-URL-Tabelle. `NAME` ist ein
optionaler Teiltreffer (Groß-/Kleinschreibung und Umlaute egal). Ohne `NAME`
erscheinen alle Einträge. Keine Netzwerkanfrage.

- Text: Tabelle `Name`, `Basis-URL`, `Standard`.
- JSON: `{"anzahl": N, "kommunen": [{"name": "...", "url": "...", "standard": true}]}`
- Kein Treffer für `NAME`: Exit 1, „nicht gefunden“ plus `tevis kommunen` als
  nächster Schritt. Das ist kein leeres Quellergebnis.

### `tevis kommune NAME`

Löst `NAME` gegen die hinterlegte Tabelle auf (Stadtname, Teiltreffer,
Umlaute egal; Kürzel wird zusätzlich akzeptiert) und speichert die Kommune als
Standard. Mit globalem `--url` wird diese URL für `NAME` gespeichert.

- Ein eindeutiger Treffer: Standard setzen, Text `Standard-Kommune: <Name>`.
- Mehrere Treffer im TTY: nummerierte Auswahl. Ohne TTY: Exit 2 mit Trefferliste.
- Kein Treffer: Exit 1 mit `tevis kommunen` als nächstem Schritt.
- JSON: `{"kommune": "...", "base_url": "...", "gespeichert": true}`

### `tevis behoerden`

Lädt Schritt 1 der Standard-Kommune und listet die Funktionseinheiten mit Namen
und interner Kennung.

- Text: Tabelle `Behörde` (die Kennung erscheint nur zur Orientierung).
- JSON: `{"kommune": "...", "anzahl": N, "behoerden": [{"name": "...", "md": 13}]}`
- Ausdrückliche Leermeldung der Quelle („Keine Funktionseinheiten verfügbar“):
  Exit 0, `"anzahl": 0`.
- Quellhinweis im 200-Body („Sitzung abgelaufen“, „Ungültiger Mandant“,
  „Zu viele Treffer“, „Suche einschränken“) oder unerwartete Seite: Exit 1
  bzw. 3 mit nächstem Schritt, nie `"anzahl": 0`.

### `tevis anliegen BEGRIFF [--behoerde NAME]`

Sucht Anliegen per Teiltreffer; Umlaute und Groß-/Kleinschreibung sind egal.
`BEGRIFF` ist positional, `--behoerde NAME` grenzt auf eine Funktionseinheit
ein (Name oder `md`).

Ohne `--behoerde` werden die Funktionseinheiten der Startseite durchsucht,
Bürgeramt-Einheiten zuerst; die Suche endet, sobald eine Einheit Treffer
liefert. Dadurch bleibt die Zahl der Anfragen klein und der übliche Fall
(„Personalausweis“) landet direkt beim Bürgeramt.

- Text: nummerierte Liste `1) <Anliegen> [<Behörde>]`.
- JSON: `{"anzahl": N, "anliegen": [{"name": "...", "behoerde": "...", "md": 13, "cnc_id": 5890}]}`
- Gültige Liste ohne Treffer für `BEGRIFF`: Exit 0, `"anzahl": 0`, mit klarer
  Textmeldung.
- Ausdrückliche Leermeldung der Quelle: Exit 0, `"anzahl": 0`.
- Quellhinweis im 200-Body: Fehler-Exit ≠ 0 mit nächstem Schritt, nie
  `"anzahl": 0`.
- Unbekannte `--behoerde`: Exit 1, „nicht gefunden“ plus `tevis behoerden`.

### `tevis termine ANLIEGEN [Optionen]`

Löst `ANLIEGEN` (wie `tevis anliegen`, exakter Name bevorzugt) und `--standort`
auf Namen auf, lädt die Terminvorschläge und gibt die nächsten freien Termine
aus. Clientseitige Filter greifen **vor** `--limit` und vor der Ausgabe.
Folgewochen werden nachgeladen, bis das Limit erreicht, `--bis` erreicht oder
die Quelle am Ende ist. Ohne `--bis` wird nur das aktuelle Fenster geladen;
mit `--ab` in der Zukunft wird zusätzlich ein Fenster ab `--ab` geladen.

| Option | Bedeutung |
|---|---|
| `--behoerde NAME` | Funktionseinheit per Name oder `md`. |
| `--standort NAME` | Standort per Name (Teiltreffer, Umlaute egal). Ohne Angabe wird „Zentrale“ bevorzugt, sonst der erste Standort. |
| `--ab TT.MM.JJJJ` | Frühestes Datum (inklusive). Standard: heute (`TEVIS_HEUTE`). |
| `--bis TT.MM.JJJJ` | Spätestes Datum (inklusive); löst das Nachladen von Folgewochen aus. |
| `--vor HH:MM` | Nur Termine strikt vor dieser Uhrzeit. |
| `--nach HH:MM` | Nur Termine ab dieser Uhrzeit (inklusive). |
| `--wochentag mo,di` | Komma-Liste aus `mo,di,mi,do,fr,sa,so` (Groß-/Kleinschreibung egal). |
| `--limit N` | Maximale Trefferzahl, positive Ganzzahl. Standard: 20. |

Ungültige Werte (`--vor 25:00`, `--wochentag xx`, `--ab 31.02.2026`,
`--limit 0`) sind Usage-Fehler: Exit 2 mit den erlaubten Werten, bevor eine
Netzwerkanfrage startet. `--ab` nach `--bis` ist ebenfalls Exit 2.

- Text: Tabelle `Nr  Datum       Wochentag  Uhrzeit  Standort`, Datum als
  `TT.MM.JJJJ`.
- JSON: `{"anzahl": N, "zeitraum": {"ab": "07.12.2026", "bis": "18.12.2026"}, "termine": [{"nr": 1, "datum": "08.12.2026", "wochentag": "Dienstag", "uhrzeit": "08:15", "standort": "Bürgeramt Zentrale"}]}`
- Ausdrückliche Leermeldung der Quelle („Keine Zeiten verfügbar“ /
  „Kein freier Termin verfügbar“): Exit 0, `"anzahl": 0`, Text
  `Keine freien Termine für "<Anliegen>" im Zeitraum <ab>–<bis>.`
- WAF-400, Sitzungsablauf, unbekanntes Anliegen oder unerwartete Seite: eigener
  Fehler, Exit 1 bzw. 3, mit nächstem Schritt; nie `"anzahl": 0`.
- Die gefundenen Termine inklusive der versteckten Formularfelder werden als
  letzte Liste im State gespeichert (Grundlage für `tevis buchen NR`).

### `tevis buchen NR [--confirm]`

Bucht den Termin Nummer `NR` aus der letzten `tevis termine`-Liste.

Ablauf:

1. Letzte Liste laden; fehlt sie: Exit 4 mit `tevis termine …` als nächstem
   Schritt.
2. Profil aus `~/.config/tevis-cli/profil` oder `TEVIS_NAME`/`TEVIS_EMAIL`
   laden. Fehlt es und es gibt kein TTY: Exit 4 mit `tevis profil`. Im TTY
   werden Name, E-Mail und optional Telefon abgefragt.
3. Zusammenfassung ausgeben: Behörde/Anliegen, Standort, Datum/Uhrzeit, Name,
   E-Mail, danach die Rechenaufgabe aus Schritt 5 abfragen.
4. Im TTY `Termin verbindlich buchen? [j/N]` (Default Nein).
   - `N`: kein verbindlicher Request, Exit 0.
   - `j`: **alle** Formularschritte inklusive `POST /personaldata` senden.
5. Ohne TTY **oder** mit `--json` und ohne `--confirm`: nur Vorschau, kein
   verbindlicher Request, Exit 0 mit `"gebucht": false`. Mit `--confirm`: ohne
   Rückfrage alle Schritte senden (nur für Agenten). `--json` fragt nie
   interaktiv nach Captcha oder `[j/N]`; ohne `--confirm` wird nichts
   Verbindliches gesendet.

- Text bei Erfolg: `Termin reserviert. Bitte bestätigen Sie den Link in der
  Bestätigungsmail.`
- JSON: `{"gebucht": true, "termin": {...}, "bestaetigung": "..."}`
  bzw. bei Vorschau `{"gebucht": false, "termin": {...}, "vorschau": true}`.
- Ungültige `NR`: Exit 2 mit Bereich und `tevis termine` als nächstem Schritt.

### `tevis watch …`

`watch` prüft vorhandene Watches auf früher frei werdende Termine.

| Aufruf | Bedeutung |
|---|---|
| `tevis watch add ANLIEGEN --vor-datum TT.MM.JJJJ [termine-Optionen]` | Watch anlegen. `--vor-datum` ist Pflicht. Führt sofort eine erste Prüfung aus und meldet aktuell passende frühere Termine. |
| `tevis watch list` | Watches mit Nummer, Anliegen, Standort und `--vor-datum` auflisten. |
| `tevis watch remove NR` | Watch löschen; idempotent, unbekannte Nummer: Exit 1. |
| `tevis watch [--einmal]` | Alle Watches prüfen. Ohne `--einmal` Schleife mit Intervall ≥ 300 s; mit `--einmal` genau ein Durchlauf. |

- Text: Tabelle mit Watch-Nummer, Anliegen, Datum, Uhrzeit, Standort.
- JSON: `{"anzahl": N, "watches": [...]}` für Listen,
  `{"anzahl": N, "frueher": [...]}` für Prüfungen.
- Keine neuen früheren Termine: Text `Keine neuen früheren Termine.`,
  Exit 0, `"anzahl": 0`.
- Quellhinweis im 200-Body oder Quellfehler: Fehler-Exit ≠ 0 mit nächstem
  Schritt. Watch meldet dabei **nicht** „keine neuen“ und nie `"anzahl": 0`.

### `tevis profil [--loeschen]`

Speichert Name, E-Mail und optional Telefon lokal. Kein Login, keine
Kontoanlage.

- Im TTY interaktive Abfrage: `Name:`, `E-Mail:`, `Telefon (optional):`.
- `TEVIS_NAME`, `TEVIS_EMAIL`, `TEVIS_TELEFON` sind nur ein Fallback für
  Agenten. Im TTY ohne `--json` fragt `tevis profil` weiterhin interaktiv;
  mit `--json` oder ohne TTY werden die Env-Werte ohne Prompt übernommen.
- Datei `~/.config/tevis-cli/profil` (Modus 0600), Ordner
  `~/.config/tevis-cli` (0700). `--loeschen` löscht idempotent; Exit 0.
- JSON: `{"name": "...", "email": "...", "telefon": "...", "gespeichert": true, "pfad": "..."}`
  bzw. bei `--loeschen` `{"geloescht": true}`. Ohne TTY und ohne Env: Exit 4
  mit `tevis profil` als nächstem Schritt.

## Exit-Codes

| Code | Bedeutung |
|---|---|
| 0 | Erfolg (auch ausdrückliche Leermeldung der Quelle mit `"anzahl": 0`). |
| 1 | Nicht gefunden: unbekannte Kommune/Behörde/Anliegen/Watch, HTTP 404/410, Quellhinweis „nicht gefunden“/„Ungültiger Mandant“. |
| 2 | Usage: unbekanntes Unterkommando, fehlendes/ungültiges Argument, ungültiger Filterwert, mehrdeutige Auswahl ohne TTY, ungültige `NR`. |
| 3 | Netz/Quelle: Verbindungsfehler, WAF-400, Sitzungsablauf, unerwartete Weiterleitung, unerwarteter Inhaltstyp, Quellhinweis im 200-Body. Temporär: „später erneut versuchen“. |
| 4 | Voraussetzung fehlt: keine Standard-Kommune, kein Profil, keine letzte Terminliste. |

Fehlerklassen werden **vor** dem Parsen anhand von HTTP-Status und
Content-Type bestimmt. 404/410, 30x auf die Start-/Suchseite und 200 mit
falschem Content-Type sind nie „keine Treffer“.

## Konfiguration, State, Cache

| Pfad | Inhalt | Rechte |
|---|---|---|
| `~/.config/tevis-cli/config.json` | Standard-Kommune und Basis-URL | 0600 (Ordner 0700) |
| `~/.config/tevis-cli/profil` | Name, E-Mail, optional Telefon | 0600 (Ordner 0700) |
| `~/.local/state/tevis-cli/letzte-termine.json` | letzte Terminliste inkl. Formularfelder | 0600 (Ordner 0700) |
| `~/.local/state/tevis-cli/watches.json` | angelegte Watches | 0600 (Ordner 0700) |
| `~/.cache/tevis-cli/` | Zwischenspeicher (z. B. Funktionsliste) | 0700 |

Die XDG-Pfade (`XDG_CONFIG_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME`) werden
respektiert. Ohne diese Variablen gelten die oben genannten Pfade unter `HOME`.

## Umgebungsvariablen

| Variable | Bedeutung |
|---|---|
| `TEVIS_BASE_URL` | Basis-URL einer TEVIS-Instanz (für Fake-Server und Tests); gleiche Wirkung wie `--url`. |
| `TEVIS_HEUTE` | Friert das heutige Datum als `JJJJ-MM-TT` ein (nur für deterministische Tests). |
| `TEVIS_NAME` | Agenten-Fallback für den Namen im Profil. |
| `TEVIS_EMAIL` | Agenten-Fallback für die E-Mail im Profil. |
| `TEVIS_TELEFON` | Agenten-Fallback für das optionale Telefon im Profil. |
| `NO_COLOR` | Deaktiviert Farbausgabe. |

Es gibt bewusst kein `credential_env` und keinen `login`-Befehl.

## Verhalten gegenüber der Quelle

- Ehrlicher User-Agent mit Repo-URL
  (`tevis-cli/<version> (+https://github.com/smlfg/tevis-cli)`).
- Höchstens eine Anfrage pro Sekunde, sequenziell. `watch` fragt höchstens
  alle fünf Minuten.
- Nur Cookies der Ziel-Instanz werden gespeichert, nie fremde Cookies.
- Airlock-WAF: Bei 303 auf `/error_path/400.html` oder 400-WAF-Seite wird die
  Fehlerseite einmal gefolgt, kurz gewartet und bis zu drei Mal wiederholt;
  danach Exit 3 mit „später erneut versuchen“. Eine WAF-Seite ist **nie** eine
  leere Trefferliste.
- Ausdrückliche Leermeldungen der Quelle werden erkannt. Hinweise im 200-Body
  („zu viele Treffer“, „Suche einschränken“, „Sitzung abgelaufen“,
  „Ungültiger Mandant“) werden als Fehler mit nächstem Schritt gemeldet.
