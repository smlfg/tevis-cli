# tevis

Inoffizielles Kommandozeilenwerkzeug für den TEVIS-Terminservice (Kommunix,
ekom21 und verwandte Instanzen). Es sucht Behörden, Anliegen und freie Termine
und reserviert einen Termin. Kein Login, keine Kontoanlage.

## Schnellstart

```sh
pipx install git+https://github.com/smlfg/tevis-cli
tevis kommune Frankfurt
tevis anliegen Personalausweis
tevis termine Personalausweis --vor 10:00
tevis profil
tevis buchen 1
```

`tevis kommune Frankfurt` setzt die Standard-Kommune. `tevis anliegen` sucht
per Name, `tevis termine` zeigt freie Termine und filtert clientseitig. Die
persönlichen Daten liegen lokal in `~/.config/tevis-cli/profil` (Datei 0600).
`tevis buchen 1` zeigt eine Zusammenfassung und fragt im Terminal
`Termin verbindlich buchen? [j/N]`; erst nach `j` wird die Reservierung
gesendet.

## Befehle

```sh
tevis kommunen [NAME]                 # bekannte TEVIS-Instanzen
tevis kommune NAME                    # Standard-Kommune setzen
tevis behoerden                       # Funktionseinheiten der Kommune
tevis anliegen BEGRIFF [--behoerde NAME]
tevis termine ANLIEGEN [Optionen]
tevis buchen NR [--confirm]
tevis watch add ANLIEGEN --vor-datum TT.MM.JJJJ
tevis watch list
tevis watch remove NR
tevis watch [--einmal]
tevis profil [--loeschen]
```

`tevis termine` kennt `--behoerde`, `--standort`, `--ab`, `--bis`, `--vor`,
`--nach`, `--wochentag` und `--limit`. Filter werden vor dem Limit angewendet;
Folgewochen werden bis `--bis` nachgeladen. Beispiele:

```sh
tevis anliegen Pass --behoerde "Bürgeramt Frankfurt"
tevis termine Personalausweis --standort "Bürgeramt Zentrale"
tevis termine Personalausweis --ab 08.12.2026 --bis 31.12.2026 --limit 10
tevis termine Personalausweis --wochentag mo,di,fr --nach 08:00 --vor 12:00
tevis watch add Personalausweis --vor-datum 20.12.2026 --nach 08:00
```

Ohne TTY oder mit `--json` (vor oder nach dem Unterkommando) gibt das Werkzeug
genau ein JSON-Objekt aus; im Terminal erscheinen lesbare Tabellen. Beliebige
TEVIS-kompatible Instanzen sind über `--url` oder `TEVIS_BASE_URL` nutzbar.

## Konfiguration

| Pfad | Inhalt | Rechte |
|---|---|---|
| `~/.config/tevis-cli/config.json` | Standard-Kommune und Basis-URL | 0600 |
| `~/.config/tevis-cli/profil` | Name, E-Mail, optional Telefon | 0600 |
| `~/.local/state/tevis-cli/` | letzte Terminliste und Watches | 0700 |
| `~/.cache/tevis-cli/` | Zwischenspeicher | 0700 |

Umgebungsvariablen: `TEVIS_BASE_URL`, `TEVIS_HEUTE` (Datum für Tests),
`TEVIS_NAME`, `TEVIS_EMAIL`, `TEVIS_TELEFON` (Agenten-Fallback), `NO_COLOR`.
Es gibt keinen `login`-Befehl; TEVIS braucht keinen Account.

## Exit-Codes

| Code | Bedeutung |
|---|---|
| 0 | Erfolg, auch ausdrückliche Leermeldung der Quelle |
| 1 | Nicht gefunden (Kommune, Behörde, Anliegen, 404/410, Quellhinweis) |
| 2 | Usage, ungültiger Filterwert, mehrdeutige Auswahl ohne TTY |
| 3 | Netz/Quelle (Verbindung, WAF, Sitzungsablauf, unerwartete Seite) |
| 4 | Voraussetzung fehlt (Standard-Kommune, Profil, letzte Terminliste) |

## Hinweis

Dieses Projekt ist **inoffiziell** und nicht mit TEVIS, Kommunix, ekom21 oder
einer Kommune verbunden. Es gibt keine Zusage auf Verfügbarkeit oder
Vollständigkeit. Bitte nur eigene echte Anliegen buchen und keine Termine auf
Vorrat reservieren; Anfragen laufen höchstens einmal pro Sekunde, `watch`
höchstens alle fünf Minuten. Die Live-Erkundung reichte lesend bis Schritt 5;
das Absenden von Schritt 5/6 wurde nicht live ausgeführt.

## Lizenz

MIT, Copyright smlfg. Siehe [LICENSE](LICENSE).
