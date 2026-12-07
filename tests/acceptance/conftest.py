"""Gemeinsame Fixtures der Akzeptanztests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
HARNESS = REPO / "tests" / "harness"
for path in (HERE, HARNESS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import _util  # noqa: E402
from fake_server import FakeServer  # noqa: E402
from ux_spec import UxSpec, parse  # noqa: E402


@pytest.fixture
def ux_spec() -> UxSpec:
    return parse(REPO / "docs" / "UX.md")


@pytest.fixture
def workspace() -> Path:
    return _util.workspace()


@pytest.fixture
def fake(ux_spec: UxSpec, workspace: Path):
    with FakeServer(ux_spec, REPO) as server:
        yield server, _util.environment(workspace, server)
