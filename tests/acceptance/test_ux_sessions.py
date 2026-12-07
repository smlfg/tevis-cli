"""Akzeptanztests: jede Sitzung aus docs/UX.md gegen den Fake-Server."""

from __future__ import annotations

import stat

import _util


def _set_kommune(env: dict[str, str], name: str = "Frankfurt") -> None:
    result = _util.run(env, "--json", "kommune", name)
    assert result.returncode == 0, _util.combined(result)


def test_sitzung_installation_und_kommune(fake):
    _server, env = fake

    code, text = _util.run_tty(env, "kommune", "Frankfurt")
    assert code == 0, text
    assert "Standard-Kommune: Frankfurt am Main" in text

    code, text = _util.run_tty(env, "behoerden")
    assert code == 0, text
    for name in (
        "Bürgeramt Frankfurt",
        "Kraftfahrzeug-Zulassungsbehörde Frankfurt",
        "Fahrerlaubnisbehörde Frankfurt",
        "Stadtschulamt Frankfurt",
        "Fundbüro Frankfurt",
        "Versicherungsamt Frankfurt",
    ):
        assert name in text, text


def test_sitzung_anliegen_nach_namen_suchen(fake):
    _server, env = fake
    _set_kommune(env)

    code, text = _util.run_tty(env, "anliegen", "Personalausweis")
    assert code == 0, text
    assert "Personalausweis (Beantragung)" in text
    assert "Vorläufiger Personalausweis (Beantragung)" in text
    assert "Bürgeramt Frankfurt" in text
    _util.assert_no_traceback(text)


def test_sitzung_profil_hinterlegen(fake, workspace):
    _server, env = fake

    code, text = _util.run_tty(
        env,
        "profil",
        inputs=(
            ("Name:", "Erika Mustermann"),
            ("E-Mail:", "erika@example.invalid"),
            ("Telefon (optional):", ""),
        ),
    )
    assert code == 0, text
    assert "Profil gespeichert" in text
    assert "~/.config/tevis-cli/profil" in text
    _util.assert_no_traceback(text)

    profile = workspace / "xdg" / "config" / "tevis-cli" / "profil"
    assert profile.is_file()
    assert stat.S_IMODE(profile.stat().st_mode) == 0o600
    assert stat.S_IMODE(profile.parent.stat().st_mode) == 0o700


def test_sitzung_naechste_termine_vor_zehn(fake):
    _server, env = fake
    _set_kommune(env)

    code, text = _util.run_tty(env, "termine", "Personalausweis", "--vor", "10:00")
    assert code == 0, text
    for part in ("Nr", "Datum", "Wochentag", "Uhrzeit", "Standort"):
        assert part in text, text
    assert "08.12.2026" in text
    assert "Dienstag" in text
    assert "08:15" in text
    assert "11.12.2026" in text
    assert "09:00" in text
    assert "15.12.2026" in text
    assert "07:30" in text
    assert "18.12.2026" in text
    assert "09:55" in text
    assert "Bürgeramt Zentrale" in text
    assert "12:00" not in text
    assert "11:10" not in text
    _util.assert_no_traceback(text)


def test_sitzung_spaetere_wochen_anderer_standort(fake):
    _server, env = fake
    _set_kommune(env)

    code, text = _util.run_tty(
        env,
        "termine",
        "Personalausweis",
        "--standort",
        "Bürgeramt Außenstelle Harheim",
        "--bis",
        "31.12.2026",
        "--limit",
        "3",
    )
    assert code == 0, text
    assert "21.12.2026" in text
    assert "Montag" in text
    assert "12:00" in text
    assert "12:05" in text
    assert "12:10" in text
    assert "Bürgeramt Außenstelle Harheim" in text
    assert "16:40" not in text
    _util.assert_no_traceback(text)


def test_sitzung_keine_termine_im_zeitraum(fake):
    _server, env = fake
    _set_kommune(env)

    code, text = _util.run_tty(
        env,
        "termine",
        "Personalausweis",
        "--standort",
        "Bürgeramt Zentrale",
        "--ab",
        "28.12.2026",
        "--bis",
        "10.01.2027",
    )
    assert code == 0, text
    assert "Keine freien Termine" in text
    assert "Personalausweis (Beantragung)" in text
    assert "28.12.2026" in text
    assert "10.01.2027" in text
    _util.assert_no_traceback(text)


def test_sitzung_termin_verbindlich_buchen(fake):
    server, env = fake
    env = dict(env)
    env.update(
        {
            "TEVIS_NAME": "Erika Mustermann",
            "TEVIS_EMAIL": "erika@example.invalid",
        }
    )
    _set_kommune(env)

    code, text = _util.run_tty(env, "termine", "Personalausweis", "--vor", "10:00")
    assert code == 0, text

    code, text = _util.run_tty(
        env,
        "buchen",
        "1",
        inputs=(
            ("Ergebnis der Rechenaufgabe", "42"),
            ("[j/N]", "j"),
        ),
    )
    assert code == 0, text
    assert "Termin: Personalausweis (Beantragung)" in text
    assert "Standort: Bürgeramt Zentrale" in text
    assert "Datum: Dienstag, 08.12.2026, 08:15 Uhr" in text
    assert "Name: Erika Mustermann" in text
    assert "E-Mail: erika@example.invalid" in text
    assert "Termin reserviert." in text
    _util.assert_no_traceback(text)

    sent = [step_id for step_id, _rec in server.sent_formsteps()]
    assert "termin_oeffnen" in sent, sent
    assert "persoenliche_daten" in sent, sent
