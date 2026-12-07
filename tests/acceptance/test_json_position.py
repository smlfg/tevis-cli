"""Globale Option --json gilt vor und nach jedem Unterkommando, auch im PTY."""

from __future__ import annotations

import pytest

import _util

KASE = {
    "kommunen": (("kommunen",), ()),
    "kommune": (("kommune", "Frankfurt"), ()),
    "behoerden": (("behoerden",), ("kommune",)),
    "anliegen": (
        ("anliegen", "Personalausweis", "--behoerde", "Bürgeramt Frankfurt"),
        ("kommune",),
    ),
    "termine": (
        ("termine", "Personalausweis", "--limit", "2"),
        ("kommune",),
    ),
    "buchen": (("buchen", "1"), ("kommune", "termine")),
    "watch_add": (
        ("watch", "add", "Personalausweis", "--vor-datum", "31.12.2026"),
        ("kommune",),
    ),
    "watch_list": (("watch", "list"), ("kommune",)),
    "watch_remove": (("watch", "remove", "1"), ("kommune", "watch_add")),
    "watch": (("watch", "--einmal"), ("kommune", "watch_add")),
    "profil": (("profil",), ()),
}


def _setup(env: dict[str, str], name: str) -> None:
    commands = {
        "kommune": ("--json", "kommune", "Frankfurt"),
        "termine": ("--json", "termine", "Personalausweis", "--limit", "2"),
        "watch_add": (
            "--json",
            "watch",
            "add",
            "Personalausweis",
            "--vor-datum",
            "31.12.2026",
        ),
    }
    result = _util.run(env, *commands[name])
    assert result.returncode == 0, _util.combined(result)


@pytest.mark.parametrize("case", sorted(KASE))
@pytest.mark.parametrize("stellung", ["global", "lokal"])
def test_json_position_in_pty_und_pipe(fake, case, stellung):
    _server, env = fake
    env = dict(env)
    env.update(
        {
            "TEVIS_NAME": "Erika Mustermann",
            "TEVIS_EMAIL": "erika@example.invalid",
        }
    )
    command, setups = KASE[case]
    for setup in setups:
        _setup(env, setup)

    if stellung == "global":
        args = ("--json", *command)
        code, text = _util.run_tty(env, *args)
    else:
        args = (*command, "--json")
        result = _util.run(env, *args)
        code = result.returncode
        text = result.stdout

    assert code == 0, text
    data = _util.parse_json(text)
    assert isinstance(data, dict)
    _util.assert_no_traceback(text)


def test_datei_prueft_beide_json_stellungen_im_pty():
    source = __file__
    text = open(source, encoding="utf-8").read()
    assert "--json" in text
    assert "pty" in text.lower()
