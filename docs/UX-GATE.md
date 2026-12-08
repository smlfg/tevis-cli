# UX-Gate-Bericht

- Datum: 08.12.2026
- Tool: `tevis`
- Repo: `tevis-cli`

Beide Läufe wurden gegen den Fake-Server aus `docs/UX.md` ausgeführt.

## ux_check.py

- Befehl: `python3 tests/harness/ux_check.py . --report scratch/ux_check.md`
- Exit-Code: 0
- Ergebnis: PASS

| ID | Ergebnis | Befund |
|---|---|---|
| UX00 | PASS | 46 Request(s) am Fake-Server, keine Fremdverbindung |
| UX01 | PASS | docs/UX.md: 7 Sitzungen, 2 formsteps |
| UX02 | PASS | keine Credential-Env-Variablen gefunden |
| UX03 | PASS | --help, --version und 8 Unterkommandos mit Exit 0 |
| UX04 | PASS | 8 Unterkommandos ohne Pflicht-Option statt positional |
| UX05 | PASS | 7 Sitzungen ohne JSON/Traceback im TTY |
| UX06 | PASS | Schnellstart: 5 Tool-Befehle, Installation passt |
| UX07 | PASS | 1 schreibende Sitzung(en) mit [j/N] |
| UX08 | PASS | alle formsteps in Reihenfolge und mit allen Feldern gesendet |
| UX09 | PASS | 1 schreibende Sitzung(en): kein Login vorausgesetzt, (a) übersprungen; Formfelder vollständig |

## ux_session.py

- Befehl: `python3 tests/harness/ux_session.py . --report scratch/ux_session.md`
- Exit-Code: 0
- Ergebnis: PASS

| Sitzung | Lauf | Ergebnis | Befund |
|---|---|---|---|
| Installation und Kommune wählen | 1 | PASS | OK |
| Anliegen nach Namen suchen | 1 | PASS | OK |
| Profil hinterlegen statt Login | 1 | PASS | OK |
| Nächste Termine vor 10 Uhr | 1 | PASS | OK |
| Spätere Wochen an einem anderen Standort | 1 | PASS | OK |
| Keine Termine im Zeitraum | 1 | PASS | OK |
| Termin verbindlich buchen | a (N) | PASS | OK |
| Termin verbindlich buchen | b (j) | PASS | OK |

## Umgebung

- `pytest`: 86 passed (`scratch/venv/bin/python -m pytest -q`).
