# UX-Spec: tevis

`tevis` ist ein inoffizielles Kommandozeilenwerkzeug für den TEVIS-Terminservice
von ekom21 und verwandten Instanzen. Es ist nicht mit ekom21 verbunden. Menschen
suchen damit nach Behörden, Anliegen und freien Terminen und reservieren einen
Termin. TEVIS kennt kein Konto und keinen Login: Die persönlichen Daten werden
lokal im Profil gespeichert und erst beim verbindlichen Schritt an die Behörde
gesendet.

Die Spezifikation wurde am 07.12.2026 live gegen
`https://tevis.ekom21.de/fra/` erkundet (Schritte 1 bis 5, ohne Absenden der
verbindlichen Reservierung). Der letzte Schritt ist nachgebaut und als
`synthetisch` markiert.

## Meta

`TEVIS_BASE_URL` überschreibt die Basis-URL. `TEVIS_HEUTE` friert das Datum für
deterministische Tests ein. `TEVIS_NAME` und `TEVIS_EMAIL` sind nur ein
Fallback für Agenten; `tevis profil` fragt im Terminal weiterhin interaktiv.
Es gibt bewusst kein `credential_env` und keinen `login`-Befehl.

```ux-meta
{"tool": "tevis",
 "install": "pipx install git+https://github.com/smlfg/tevis-cli",
 "base_url_env": "TEVIS_BASE_URL",
 "env": {"TEVIS_HEUTE": "2026-12-07",
         "TEVIS_NAME": "Erika Mustermann",
         "TEVIS_EMAIL": "erika@example.invalid"}}
```

## Sitzungen

### Installation und Kommune wählen

`tevis kommune` merkt sich die Standard-Kommune in der lokalen Konfiguration.
`tevis behoerden` zeigt die Funktionseinheiten der Kommune mit ihren Namen,
damit niemand interne IDs nachschlagen muss.

```ux-session
$ pipx install git+https://github.com/smlfg/tevis-cli
$ tevis kommune Frankfurt
< Standard-Kommune: Frankfurt am Main
$ tevis behoerden
< Kraftfahrzeug-Zulassungsbehörde Frankfurt
< Fahrerlaubnisbehörde Frankfurt
< 35.13 Ausbildung, Studium, EU Frankfurt
< Bürgeramt Frankfurt
< Stadtschulamt Frankfurt
< Fundbüro Frankfurt
< Versicherungsamt Frankfurt
! exit 0
```

### Anliegen nach Namen suchen

Der Suchbegriff ist positional. Die Ausgabe nennt Anliegen und Funktionseinheit,
damit ein Mensch direkt weiterarbeiten kann. Bei mehreren Treffern erscheint im
Terminal eine nummerierte Auswahl.

```ux-session
$ tevis anliegen Personalausweis
< 1) Personalausweis (Beantragung) [Bürgeramt Frankfurt]
< 2) Vorläufiger Personalausweis (Beantragung) [Bürgeramt Frankfurt]
! exit 0
```

### Profil hinterlegen statt Login

TEVIS verlangt kein Konto. Das Profil liegt unter
`~/.config/tevis-cli/profil`, das Verzeichnis mit Rechten 0700, die Datei mit
0600. Das Telefonfeld ist optional und wird hier leer gelassen.

```ux-session
$ tevis profil
< Name:
> Erika Mustermann
< E-Mail:
> erika@example.invalid
< Telefon (optional):
>
< Profil gespeichert: ~/.config/tevis-cli/profil
! exit 0
```

### Nächste Termine vor 10 Uhr

`tevis termine` löst Anliegen und Standort auf Namen auf und zeigt eine Tabelle
mit Datum, Wochentag, Uhrzeit und Standort. `--vor 10:00` filtert clientseitig,
bevor die Ausgabe begrenzt wird. Die Beispielseite enthält auch spätere
Uhrzeiten; sie erscheinen hier nicht.

```ux-session
$ tevis termine Personalausweis --vor 10:00
< Nr  Datum       Wochentag  Uhrzeit  Standort
< 1   08.12.2026  Dienstag   08:15    Bürgeramt Zentrale
< 2   11.12.2026  Freitag    08:05    Bürgeramt Zentrale
< 3   11.12.2026  Freitag    09:00    Bürgeramt Zentrale
< 4   15.12.2026  Dienstag   07:30    Bürgeramt Zentrale
< 5   18.12.2026  Freitag    09:55    Bürgeramt Zentrale
! exit 0
```

### Spätere Wochen an einem anderen Standort

Reicht das Standardfenster nicht, fragt das Werkzeug weitere Wochen bis `--bis`
ab. Die Beispielseite liefert für den 21.12.2026 Termine in Harheim.

```ux-session
$ tevis termine Personalausweis --standort "Bürgeramt Außenstelle Harheim" --bis 31.12.2026 --limit 3
< Nr  Datum       Wochentag  Uhrzeit  Standort
< 1   21.12.2026  Montag     12:00    Bürgeramt Außenstelle Harheim
< 2   21.12.2026  Montag     12:05    Bürgeramt Außenstelle Harheim
< 3   21.12.2026  Montag     12:10    Bürgeramt Außenstelle Harheim
! exit 0
```

### Keine Termine im Zeitraum

Null Treffer mit Exit 0 gibt es nur, wenn die Seite das ausdrücklich meldet
(„Keine Zeiten verfügbar“ / „Kein freier Termin verfügbar“). Ein WAF-Fehler
oder eine unerwartete Seite ist kein leerer Treffer.

```ux-session
$ tevis termine Personalausweis --standort "Bürgeramt Zentrale" --ab 28.12.2026 --bis 10.01.2027
< Keine freien Termine für "Personalausweis (Beantragung)" im Zeitraum 28.12.2026–10.01.2027.
! exit 0
```

### Termin verbindlich buchen

`tevis termine` legt die gefundenen Termine inklusive der versteckten
Formularfelder in der Sitzung ab. `tevis buchen` zeigt zuerst Termin, Standort,
Datum, Name und E-Mail. Das Öffnen des Personalformulars (POST `/suggest`) ist
kein verbindlicher Schritt und darf vor der Bestätigung passieren; die
Rechenaufgabe aus Schritt 5 wird vor der Sicherheitsabfrage abgefragt. Erst nach
`j` wird POST `/personaldata` gesendet. `N` beendet ohne verbindlichen Request.

```ux-session
$ tevis termine Personalausweis --vor 10:00
< 1   08.12.2026  Dienstag   08:15    Bürgeramt Zentrale
< 2   11.12.2026  Freitag    08:05    Bürgeramt Zentrale
$ tevis buchen 1
< Termin: Personalausweis (Beantragung)
< Standort: Bürgeramt Zentrale
< Datum: Dienstag, 08.12.2026, 08:15 Uhr
< Name: Erika Mustermann
< E-Mail: erika@example.invalid
< Sicherheitsabfrage (Ergebnis der Rechenaufgabe):
> 42
< Termin verbindlich buchen? [j/N]
> j
< Termin reserviert. Bitte bestätigen Sie den Link in der Bestätigungsmail.
! exit 0
```

## Lesende Routen

Die Routen bilden den erkundeten Ablauf ab. `/suggest` mit
`filter_date_from=28.12.2026` liefert die ausdrückliche Leermeldung; ein anderer
späterer Zeitraum liefert das Harheimer Fenster. Die spezifischen Routen stehen
vor der allgemeinen `/suggest`-Route. `POST /location` antwortet im Fake mit der
Standortseite; das Werkzeug ruft danach `GET /suggest` auf.

```ux-routes
[{"method": "GET", "path": "/", "response": "tests/fixtures/ux/start.html", "status": 200, "content_type": "text/html; charset=utf-8"},
 {"method": "GET", "path": "/select2", "query_contains": "md=13", "response": "tests/fixtures/ux/select2_buergeramt.html", "status": 200, "content_type": "text/html; charset=utf-8"},
 {"method": "GET", "path": "/location", "query_contains": "cnc-5890=1", "response": "tests/fixtures/ux/location.html", "status": 200, "content_type": "text/html; charset=utf-8"},
 {"method": "POST", "path": "/location", "response": "tests/fixtures/ux/location.html", "status": 200, "content_type": "text/html; charset=utf-8"},
 {"method": "GET", "path": "/suggest", "query_contains": "filter_date_from=28.12.2026", "response": "tests/fixtures/ux/suggest_keine_zeiten.html", "status": 200, "content_type": "text/html; charset=utf-8"},
 {"method": "GET", "path": "/suggest", "query_contains": "filter_date_from=", "response": "tests/fixtures/ux/suggest_later.html", "status": 200, "content_type": "text/html; charset=utf-8"},
 {"method": "GET", "path": "/suggest", "response": "tests/fixtures/ux/suggest.html", "status": 200, "content_type": "text/html; charset=utf-8"}]
```

## Formularschritte der schreibenden Aktion

Schritt 1 wurde live erkundet: POST `/suggest` wählt den Termin aus und zeigt das
Personalformular, reserviert aber noch nichts. Schritt 2 ist die verbindliche
Reservierung. Er wurde live nie abgesendet, weil Schritt 5 eine Bild-Rechenaufgabe
verlangt; die Antwortseite ist nachgebaut und als `synthetisch` markiert.

```ux-formsteps
[{"id": "termin_oeffnen", "method": "POST", "path": "/suggest", "sends": ["start", "end", "day", "block", "hour", "week", "date", "cal", "checksum", "pow_token", "pow_nonce"], "response": "tests/fixtures/ux/personaldata.html", "before_confirm": true, "live": "erkundet"},
 {"id": "persoenliche_daten", "method": "POST", "path": "/personaldata", "sends": ["vorname", "nachname", "email", "emailCheck", "captcha_code", "hunangskrukka", "pow_token", "pow_nonce"], "response": "tests/fixtures/ux/bestaetigung.html", "final": true, "live": "synthetisch"}]
```

## Erkundete TEVIS-Instanzen

Am 07.12.2026 geprüft; alle antworteten mit HTTP 200 und „Schritt 1 von 6“.
Die Liste ist der Anfang der im Paket hinterlegten Kommune-zu-URL-Tabelle.

- Frankfurt am Main: `https://tevis.ekom21.de/fra/`
- Darmstadt: `https://tevis.ekom21.de/dar/`
- Darmstadt-Dieburg: `https://tevis.ekom21.de/stdar/`
- Schmitten: `https://tevis.ekom21.de/ttz/`
- Eiterfeld: `https://tevis.ekom21.de/etd/`
- ekom21 Bürgerservice: `https://tevis.ekom21.de/ek21/`
- Stadt Offenbach: `https://tevis.ekom21.de/offkul/`
- hbe Bürgerservice: `https://tevis.ekom21.de/hbe/`
- Landkreis Lüneburg: `https://landkreis-lueneburg.termine-reservieren.online/`
- Verbandsgemeinde Konz: `https://vg-konz.termine-reservieren.online/`
- Stadt Oranienburg: `https://stadt-oranienburg.termine-reservieren.online/`

## Betriebsnotizen

- TEVIS nutzt eine Cookie-Sitzung. Das Werkzeug speichert nur die Cookies der
  Ziel-Instanz, nie fremde Cookies.
- Die Airlock-WAF antwortet zeitweise mit 303 auf `/error_path/400.html` oder
  mit einer 400-Seite. Das ist kein leerer Termin. Das Werkzeug folgt der
  Fehlerseite einmal, wartet kurz und versucht es erneut; nach mehreren
  Fehlversuchen endet es mit Exit 3 (temporärer Fehler) und nennt den nächsten
  Schritt.
- Anfragen laufen sequenziell mit mindestens einer Sekunde Abstand. `watch`
  fragt höchstens alle fünf Minuten.
- Schritt 5 verlangt Vorname, Nachname, E-Mail, E-Mail-Wiederholung und die
  Rechenaufgabe. Ein Honeypot-Feld `hunangskrukka` bleibt leer. Telefon und
  Datenschutz-Checkbox gibt es in diesem Formular nicht.
