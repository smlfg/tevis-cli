# tevis

Inoffizielles Kommandozeilenwerkzeug für den TEVIS-Terminservice (ekom21 und
verwandte Instanzen). Es sucht Behörden, Anliegen und freie Termine und
reserviert einen Termin. Kein Login, keine Kontoanlage: Die persönlichen Daten
bleiben lokal in `~/.config/tevis-cli/profil` (Datei 0600).

## Schnellstart

```sh
pipx install git+https://github.com/smlfg/tevis-cli
tevis kommune Frankfurt
tevis anliegen Personalausweis
tevis termine Personalausweis --vor 10:00
tevis profil
tevis buchen 1
```

`TEVIS_BASE_URL` überschreibt die Basis-URL, `TEVIS_HEUTE` friert das Datum für
Tests ein. `TEVIS_NAME`/`TEVIS_EMAIL` sind nur ein Agenten-Fallback.

## Stand

Dieser Stand enthält die vor der ersten Codezeile erkundete UX-Spezifikation
(`docs/UX.md`) und die anonymisierten Fixtures unter `tests/fixtures/ux/`.
Die Implementierung folgt als nächster Schritt.

```sh
python3 tests/harness/ux_check.py . --spec-only
```
