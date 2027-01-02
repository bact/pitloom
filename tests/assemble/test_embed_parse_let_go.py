# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The checks of one SBOM share a parse, which is let go after them: it is
several times the size of the SBOM, and a library caller's process goes on.

See also: tests/assemble/test_embed_given_sbom_checks.py (one parse for every
check).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom import _sbom_document
from pitloom._sbom_document import parsed_sbom
from pitloom.embed import embed_sbom_in_wheel, embed_wheel_sbom
from pitloom.messages import CodedValueError
from tests._wheel_fixtures import make_wheel, run_cli, spdx3_sbom

pytestmark = pytest.mark.platform


@pytest.fixture(name="parses")
def _parses(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    """What the SBOM reader parses, from a start with nothing kept."""
    parses: list[object] = []
    loads = json.loads

    def noted(data: Any, **options: Any) -> Any:
        parses.append(data)
        return loads(data, **options)

    monkeypatch.setattr(_sbom_document, "json", SimpleNamespace(loads=noted))
    parsed_sbom.cache_clear()
    return parses


def _embed_refused(wheel: Path, body: bytes) -> None:
    given = wheel.parent / "given.spdx3.json"
    given.write_bytes(body.replace(b'"demo"', b'"other"'))
    with pytest.raises(CodedValueError):
        embed_wheel_sbom(wheel, sbom_path=given)


@pytest.mark.parametrize(
    "call",
    [
        lambda wheel, _: embed_wheel_sbom(wheel),
        _embed_refused,
        embed_sbom_in_wheel,
    ],
    ids=["generated", "refused", "content"],
)
def test_a_library_call_keeps_no_parse(
    tmp_path: Path, parses: list[object], call: Callable[[Path, bytes], object]
) -> None:
    body = spdx3_sbom(pitloom_types=["build"])
    call(make_wheel(tmp_path, sboms={"s.spdx3.json": body}), body)
    assert parses
    assert parsed_sbom.cache_info().currsize == 0


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize(
    "command",
    [["embed-wheel", "--verify"], ["verify-wheel"], ["validate-wheel"]],
    ids=["embed-and-verify", "verify", "validate"],
)
def test_a_command_keeps_no_parse_of_a_wheel(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    parses: list[object],
    command: list[str],
) -> None:
    """Of several wheels, one is then not held while the next is read."""
    wheel = make_wheel(tmp_path, sboms={"s.spdx3.json": spdx3_sbom()})
    run_cli(monkeypatch, capsys, *command, wheel)
    assert parses
    assert parsed_sbom.cache_info().currsize == 0
