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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom import _sbom_document
from pitloom._sbom_document import one_sbom_check, parsed_sbom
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


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize(
    "checks", [[], ["--verify", "--validate"]], ids=["embed", "checked"]
)
def test_one_sbom_for_several_wheels_is_parsed_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    parses: list[object],
    checks: list[str],
) -> None:
    """Its later reads are deeper in the stack: each wheel has the answer that
    the check before the first one had."""
    given = tmp_path / "given.spdx3.json"
    embed_wheel_sbom(make_wheel(tmp_path), output_path=given)
    parses.clear()
    wheels = []
    for folder in ("a", "b", "c"):
        (tmp_path / folder).mkdir()
        wheels.append(make_wheel(tmp_path / folder))
    args = ["embed-wheel", "--sbom", given, *checks, *wheels]
    assert run_cli(monkeypatch, capsys, *args)[0] == 0
    assert parses == [given.read_bytes()]
    assert parsed_sbom.cache_info().currsize == 0


@pytest.mark.usefixtures("parses")
@pytest.mark.parametrize("error", [ValueError, KeyboardInterrupt, GeneratorExit])
def test_a_check_that_is_stopped_does_not_change_the_next(
    error: type[BaseException],
) -> None:
    with pytest.raises(error), one_sbom_check():
        with pytest.raises(error), one_sbom_check():
            parsed_sbom(b"[1]")
            raise error
        assert parsed_sbom.cache_info().currsize == 1
        raise error
    assert parsed_sbom.cache_info().currsize == 0
    with one_sbom_check():
        parsed_sbom(b"[2]")
    assert parsed_sbom.cache_info().currsize == 0


@pytest.mark.usefixtures("parses")
def test_a_check_in_another_thread_is_its_own() -> None:
    def check() -> int:
        with one_sbom_check():
            parsed_sbom(b"[1]")
        return parsed_sbom.cache_info().currsize

    with one_sbom_check(), ThreadPoolExecutor(1) as pool:
        assert pool.submit(check).result() == 0
