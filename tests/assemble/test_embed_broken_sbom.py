# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A broken SBOM embedded in a wheel: ``verify-wheel`` and ``validate-wheel``
fail a ``.spdx3.json`` member that is not a JSON object, and go on skipping
one in another format.

See also: tests/assemble/test_embed_unusable_sbom.py (an SBOM given to
``embed-wheel --sbom``) and tests/cli/test_cli_wheels_regressions.py
(another format, on every command).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests._wheel_fixtures import make_wheel, run_cli, spdx3_sbom

pytestmark = pytest.mark.platform

_NOT_JSON = "not valid JSON for the SBOM; "
_NOT_OBJECT = "not a JSON object for the SBOM [json-malformed]"
_HALF = spdx3_sbom()[: len(spdx3_sbom()) // 2]
_DEEP = b"[" * 200_000

#: What a ``.spdx3.json`` member holds, and what its line says.
_BROKEN = {
    "half": (_HALF, _NOT_JSON),
    "empty": (b"", _NOT_JSON),
    "text": (b"not json", _NOT_JSON),
    "not-utf8": (b'{"a": "\xff\xfe"}', _NOT_JSON),
    "too-deep": (_DEEP, _NOT_JSON),
    "nan": (b'{"a": [NaN, -Infinity]}', _NOT_JSON + "NaN is not a JSON value"),
    "array": (b"[]", _NOT_OBJECT),
    "null": (b"null", _NOT_OBJECT),
}


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize("command", ["verify-wheel", "validate-wheel"])
@pytest.mark.parametrize("kind", sorted(_BROKEN))
def test_a_broken_spdx3_member_fails_its_wheel_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: str,
    command: str,
) -> None:
    body, said = _BROKEN[kind]
    broken = make_wheel(tmp_path / "a", sboms={"S.SPDX3.json": body})
    other = make_wheel(
        tmp_path / "b", name="other", sboms={"s.cdx.json": b'{"bomFormat": "x"}'}
    )
    done = run_cli(monkeypatch, capsys, command, broken, other)
    assert done.status == 1
    unchecked = "ok" if command == "verify-wheel" else "skipped"
    assert done.out == [
        f"WHEEL={broken.name} STATUS=failed",
        f"WHEEL={other.name} STATUS={unchecked}",
    ]
    (error,) = [ln for ln in done.err if ln.startswith("ERROR: ")]
    member = f"{broken.name}/demo-1.0.dist-info/sboms/S.SPDX3.json"
    assert error.startswith(f"ERROR: loom {command}: FILE={member}: {said}")
    assert error.endswith(" [json-malformed]")
    # Said once: nothing calls the broken one a format Pitloom does not know.
    assert not any(broken.name in ln for ln in done.err if ln != error)


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize("body", [_HALF, _DEEP], ids=["half", "too-deep"])
@pytest.mark.parametrize("command", ["verify-wheel", "validate-wheel"])
def test_broken_content_under_another_name_is_not_judged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
    body: bytes,
) -> None:
    wheel = make_wheel(tmp_path, sboms={"bom.json": body})
    done = run_cli(monkeypatch, capsys, command, wheel)
    assert done.status == 0, done.err
    assert "wheel-sbom-unusable" in done.codes


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize("body", [_HALF, _DEEP], ids=["half", "too-deep"])
def test_embedding_beside_a_broken_sbom_checks_the_new_one(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    body: bytes,
) -> None:
    """``embed-wheel --verify`` judges the SBOM it embeds: a broken one
    already there is not Pitloom's to remove, nor this run's failure."""
    wheel = make_wheel(tmp_path, sboms={"old.spdx3.json": body})
    done = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--verify", "--offline")
    assert done.status == 0, done.err
    left = run_cli(
        *(monkeypatch, capsys, "verify-wheel", wheel),
        *("--sbom-filename", "old.spdx3.json"),
    )
    assert left.status == 1 and left.codes == ["json-malformed"]
