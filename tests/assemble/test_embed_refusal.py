# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A wheel the embed refuses stays as it is: one with no ``RECORD``, which
would otherwise get one that lists only the SBOM, and one with a name twice.

See also: test_embed_core.py (the embed itself) and
tests/messages/test_wheels_one_line.py (what is said).
"""

from __future__ import annotations

import os
import zipfile
from pathlib import Path

import pytest

from pitloom.embed import embed_wheel_sbom
from pitloom.messages import code_of
from tests._wheel_fixtures import (
    DIST_INFO,
    make_wheel,
    metadata,
    run_cli,
    spdx3_sbom,
    write_wheel,
)

pytestmark = pytest.mark.platform

_NAME = "demo-1.0-py3-none-any.whl"
_REFUSED = (
    f"ARCHIVE='{_NAME}' ENTRY='{DIST_INFO}/RECORD': not in the wheel; wheel refused"
)
_LONG_AGO = 1_000_000_000


def _no_record(directory: Path, **extra: bytes) -> Path:
    path = write_wheel(
        directory / _NAME,
        {
            "demo/a.py": b"",
            f"{DIST_INFO}/METADATA": metadata(),
            **{f"{DIST_INFO}/{name}": data for name, data in extra.items()},
        },
    )
    os.utime(path, (_LONG_AGO, _LONG_AGO))
    return path


def _state(path: Path) -> tuple[bytes, int, list[str]]:
    """The wheel's bytes and date, and what else its folder holds."""
    beside = sorted(p.name for p in path.parent.iterdir())
    return path.read_bytes(), path.stat().st_mtime_ns, beside


@pytest.mark.parametrize(
    "argv",
    [
        ["embed-wheel"],
        ["embed-wheel", "--sbom", "given.json"],
        ["embed-wheel", "--sbom", "given.json", "--allow-mismatch", "--verify"],
        ["embed-wheel", "--validate"],
        ["embed-wheel", "--allow-signed-wheel"],
        ["wheel", "--embed"],
    ],
    ids=["plain", "sbom", "allow", "validate", "signed", "wheel"],
)
def test_a_wheel_without_a_record_is_refused_and_left_alone(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    Path("given.json").write_bytes(spdx3_sbom())
    wheel = _no_record(tmp_path / "w")
    before = _state(wheel)
    done = run_cli(monkeypatch, capsys, *argv, "-o", "out.json", wheel)
    assert (done.status, done.out) == (1, [])
    assert done.err == [f"ERROR: loom {argv[0]}: {_REFUSED} [wheel-unusable]"]
    assert _state(wheel) == before and not Path("out.json").exists()


def test_the_library_raises_the_coded_error(tmp_path: Path) -> None:
    wheel = _no_record(tmp_path)
    before = _state(wheel)
    with pytest.raises(ValueError) as caught:
        embed_wheel_sbom(wheel)
    assert str(caught.value) == _REFUSED and code_of(caught.value) == "wheel-unusable"
    assert _state(wheel) == before


def test_no_record_comes_before_the_signature_nothing_would_be_left_of(
    tmp_path: Path,
) -> None:
    """``--allow-signed-wheel`` would not help such a wheel: not advised."""
    with pytest.raises(ValueError) as caught:
        embed_wheel_sbom(_no_record(tmp_path, **{"RECORD.jws": b"{}"}))
    assert code_of(caught.value) == "wheel-unusable"


def test_the_other_wheels_of_a_batch_are_embedded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    good = [make_wheel(tmp_path / "g", name=name) for name in ("one", "two")]
    bad = _no_record(tmp_path / "b")
    before = _state(bad)
    done = run_cli(monkeypatch, capsys, "embed-wheel", good[0], bad, good[1])
    assert done.status == 1 and _state(bad) == before
    assert sum(line.endswith(f"{_REFUSED} [wheel-unusable]") for line in done.err) == 1
    for wheel in good:
        with zipfile.ZipFile(wheel) as zf:
            assert any(".dist-info/sboms/" in name for name in zf.namelist())


@pytest.mark.parametrize("later", ["demo\\a.py", "./demo/a.py"])
def test_two_spellings_of_one_install_name_are_both_named(
    tmp_path: Path, later: str
) -> None:
    wheel = make_wheel(tmp_path, extra={"demo/a.py": b"1", later: b"2"})
    before = _state(wheel)
    with pytest.raises(ValueError) as caught:
        embed_wheel_sbom(wheel)
    assert str(caught.value).endswith(
        f"ENTRY='demo/a.py': same install name as later entry '{later}'; wheel refused"
    )
    assert code_of(caught.value) == "wheel-invalid" and _state(wheel) == before
