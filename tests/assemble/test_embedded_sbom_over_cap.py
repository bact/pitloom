# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2027-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An SBOM of a wheel over its cap is not read, by the size the wheel's index
states: the wheel is refused as for any member that cannot be read. A given
``--sbom`` over its own cap is refused once, before the wheel is changed, and no
SBOM is embedded that Pitloom would not read.

See also: test_embed_record_limits.py (the ``RECORD``, and an index that states
less than a member holds).
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from unittest import mock

import pytest

from pitloom import _wheel_sbom_location
from pitloom._wheel_sbom_location import find_embedded_sbom
from pitloom.core import given_file
from pitloom.embed import embed_sbom_in_wheel
from pitloom.messages import code_of
from pitloom.messages.wheels import WheelRefused
from tests._wheel_fixtures import DIST_INFO, make_wheel, run_cli, spdx3_sbom

pytestmark = pytest.mark.platform

_NAME = "demo-1.0-py3-none-any.whl"
_SBOM = spdx3_sbom()
_MEMBER = f"{DIST_INFO}/sboms/demo.spdx3.json"


def _over(limit: int, member: str = _MEMBER) -> str:
    return (
        f"ARCHIVE='{_NAME}' ENTRY='{member}': larger than the {limit}-byte "
        "embedded-SBOM-size cap; archive refused"
    )


def _cap(monkeypatch: pytest.MonkeyPatch, limit: int) -> None:
    monkeypatch.setattr(_wheel_sbom_location, "EMBEDDED_SBOM_MAX_BYTES", limit)


@pytest.mark.parametrize("name", [None, "demo.spdx3.json"], ids=["found", "named"])
def test_an_sbom_over_the_cap_is_refused_before_it_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str | None
) -> None:
    wheel = make_wheel(tmp_path, extra={_MEMBER: _SBOM})
    _cap(monkeypatch, len(_SBOM))
    found = find_embedded_sbom(wheel, name)
    assert found is not None and found.data == _SBOM
    _cap(monkeypatch, len(_SBOM) - 1)
    with mock.patch.object(zipfile.ZipFile, "open", autospec=True) as opened:
        with pytest.raises(WheelRefused) as caught:
            find_embedded_sbom(wheel, name)
    assert str(caught.value) == _over(len(_SBOM) - 1)
    assert code_of(caught.value) == "over-cap" and not opened.called


def test_the_size_that_counts_is_the_unpacked_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wheel = make_wheel(tmp_path)
    large = _SBOM + b"\n" * 5000
    with zipfile.ZipFile(wheel, "a", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(_MEMBER, large)
        packed = zf.getinfo(_MEMBER).compress_size
    limit = (packed + len(large)) // 2
    assert packed < limit < len(large)
    _cap(monkeypatch, limit)
    with pytest.raises(WheelRefused) as caught:
        find_embedded_sbom(wheel)
    assert str(caught.value) == _over(limit)


@pytest.mark.parametrize("command", ["verify-wheel", "validate-wheel"])
def test_a_command_that_reads_it_says_so(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
) -> None:
    pytest.importorskip("spdx3_validate")
    wheel = make_wheel(tmp_path, extra={_MEMBER: _SBOM})
    _cap(monkeypatch, 100)
    status, out, err = run_cli(monkeypatch, capsys, command, wheel)
    said = [line for line in err if _over(100) in line]
    assert status == 1 and out == [f"WHEEL={_NAME} STATUS=failed"]
    assert len(said) == 1 and said[0].endswith("[over-cap]")


def test_an_embed_leaves_such_a_wheel_as_it_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The one an embed would replace or keep, as it says of what it is."""
    large = _SBOM + b"\n" * 5000
    wheel = make_wheel(tmp_path, extra={_MEMBER: large})
    before = wheel.read_bytes()
    _cap(monkeypatch, len(large) - 1)
    with pytest.raises(WheelRefused, match="embedded-SBOM-size cap"):
        embed_sbom_in_wheel(wheel, spdx3_sbom(), sbom_filename="other.spdx3.json")
    assert wheel.read_bytes() == before


def test_no_sbom_is_embedded_that_would_not_be_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wheel = make_wheel(tmp_path)
    before = wheel.read_bytes()
    _cap(monkeypatch, len(_SBOM) - 1)
    with pytest.raises(WheelRefused) as caught:
        embed_sbom_in_wheel(wheel, _SBOM, sbom_filename="demo.spdx3.json")
    assert str(caught.value) == _over(len(_SBOM) - 1)
    assert code_of(caught.value) == "over-cap" and wheel.read_bytes() == before
    _cap(monkeypatch, len(_SBOM))
    embed_sbom_in_wheel(wheel, _SBOM, sbom_filename="demo.spdx3.json")
    found = find_embedded_sbom(wheel)
    assert found is not None and found.data == _SBOM


@pytest.mark.parametrize(
    ("there", "code"), [(True, "over-cap"), (False, "input-not-found")]
)
@pytest.mark.parametrize("validate", [False, True], ids=["embed", "validate"])
def test_a_given_sbom_that_is_not_read_is_refused_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    validate: bool,
    there: bool,
    code: str,
) -> None:
    wheel = make_wheel(tmp_path)
    before = wheel.read_bytes()
    given = tmp_path / "given.spdx3.json"
    if there:
        given.write_bytes(_SBOM)
    monkeypatch.setattr(given_file, "FETCH_MAX_BYTES", len(_SBOM) - 1)
    options = ["--sbom", given, *(["--validate"] if validate else [])]
    with mock.patch.object(Path, "read_bytes", autospec=True) as whole:
        status, _, err = run_cli(monkeypatch, capsys, "embed-wheel", wheel, *options)
    said = [line for line in err if line.startswith("ERROR: ")]
    assert status == 1 and not whole.called
    assert len(said) == 1 and said[0].endswith(f"[{code}]")
    assert wheel.read_bytes() == before
