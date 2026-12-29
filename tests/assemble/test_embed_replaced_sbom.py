# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An embed over a file of the new SBOM's own name: replaced, with one
``WARNING:`` when Pitloom did not make it, on every surface that embeds.

See also: test_embed_stale_sboms.py (the SBOMs of another name).
"""

from __future__ import annotations

import logging
import zipfile
from pathlib import Path

import pytest

from pitloom._embed_wheel import embed_sbom_in_wheel
from pitloom.embed import embed_wheel_sbom
from pitloom.logging_config import CODE_ATTR
from tests._wheel_fixtures import DIST_INFO, make_wheel, run_cli, spdx3_sbom

pytestmark = pytest.mark.platform

_NAME = "demo-1.0.spdx3.json"
_ENTRY = f"{DIST_INFO}/sboms/{_NAME}"
_OURS = spdx3_sbom("demo", "1.0", pitloom_types=["build"])
_THEIRS = _OURS.replace(b'"Pitloom"', b'"Other"')
_NEW = _OURS.replace(b'"1.0"', b'"1.0.0"')
_REPLACED = (
    f"ENTRY='{_ENTRY}': a file that does not say Pitloom made it; replaced by "
    "the new SBOM of the same name"
)


def _embedded(wheel: Path) -> bytes:
    with zipfile.ZipFile(wheel) as zf:
        assert zf.namelist().count(_ENTRY) == 1
        return zf.read(_ENTRY)


@pytest.mark.parametrize(
    ("old", "warned"),
    [
        (_THEIRS, True),
        (b'{"mine": "hand-made"}', True),
        (b"not JSON", True),
        (b"\xff\xfe\x00", True),
        (b"", True),
        (b"[" * 100_000, True),
        # Pitloom's own, whatever its type or subject, and the same bytes.
        (_OURS, False),
        (spdx3_sbom("other", "9", pitloom_types=["design"]), False),
        (_NEW, False),
        (None, False),
    ],
    ids=[
        *("other-tool", "no-graph", "no-json", "no-text", "empty", "deep"),
        *("ours", "ours-of-another", "same-bytes", "none"),
    ],
)
def test_only_a_file_pitloom_did_not_make_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, old: bytes | None, warned: bool
) -> None:
    assert _THEIRS != _OURS != _NEW
    wheel = make_wheel(tmp_path, sboms={} if old is None else {_NAME: old})
    with caplog.at_level(logging.INFO):
        embed_sbom_in_wheel(wheel, _NEW, sbom_filename=_NAME)
    assert _embedded(wheel) == _NEW
    said = [
        (r.levelname, getattr(r, CODE_ATTR), r.getMessage()) for r in caplog.records
    ]
    line = (
        "WARNING",
        "wheel-sbom-conflict/held",
        f"ARCHIVE={wheel.name!r} {_REPLACED}",
    )
    assert said == ([line] if warned else [])


def test_the_same_foreign_sbom_embedded_again_is_silent(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Nothing is lost: the bytes are the ones the wheel already holds."""
    wheel = make_wheel(tmp_path, sboms={_NAME: _THEIRS})
    with caplog.at_level(logging.INFO):
        embed_sbom_in_wheel(wheel, _THEIRS, sbom_filename=_NAME)
    assert _embedded(wheel) == _THEIRS and not caplog.messages


def test_a_file_that_cannot_be_read_is_replaced_and_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A damaged member never stopped the embed that replaces it."""
    wheel = make_wheel(tmp_path, sboms={_NAME: _THEIRS})
    data = wheel.read_bytes()
    with zipfile.ZipFile(wheel) as zf:
        start = zf.getinfo(_ENTRY).header_offset + 30 + len(_ENTRY.encode())
    wheel.write_bytes(data[:start] + b"\xff" * 8 + data[start + 8 :])
    with zipfile.ZipFile(wheel) as zf, pytest.raises(Exception):  # noqa: B017
        zf.read(_ENTRY)
    with caplog.at_level(logging.INFO):
        embed_sbom_in_wheel(wheel, _NEW, sbom_filename=_NAME)
    assert _embedded(wheel) == _NEW
    assert [m.partition(" ")[2] for m in caplog.messages] == [_REPLACED]


@pytest.mark.parametrize(
    ("cap", "extra", "read"),
    [(0, 0, True), (0, 1, False), (10_000_000, 1, True)],
    ids=["twice", "over-twice", "under-the-floor"],
)
def test_a_file_far_larger_than_the_new_sbom_is_not_read(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    cap: int,
    extra: int,
    read: bool,
) -> None:
    """One of 1.5 GB took 3 GB of memory to say who made it."""
    monkeypatch.setattr("pitloom._embed_stale._REPLACED_READ_BYTES", cap)
    old = _OURS.ljust(2 * len(_NEW) + extra)
    wheel = make_wheel(tmp_path, sboms={_NAME: old})
    with caplog.at_level(logging.INFO):
        embed_sbom_in_wheel(wheel, _NEW, sbom_filename=_NAME)
    assert _embedded(wheel) == _NEW
    assert len(caplog.messages) == (0 if read else 1)


def test_a_failed_write_does_not_say_replaced(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    wheel = make_wheel(tmp_path, sboms={_NAME: _THEIRS})

    def refuse(*_args: object) -> None:
        raise PermissionError("denied")

    monkeypatch.setattr("pitloom._embed_wheel.os.replace", refuse)
    with caplog.at_level(logging.INFO), pytest.raises(OSError):
        embed_sbom_in_wheel(wheel, _NEW, sbom_filename=_NAME)
    assert _embedded(wheel) == _THEIRS and not caplog.messages


_SURFACES: dict[str, list[str]] = {
    "embed": ["embed-wheel", "WHEEL", "--offline"],
    "given": ["embed-wheel", "WHEEL", "--sbom", "SBOM"],
    "wheel": ["wheel", "WHEEL", "--embed", "--offline"],
}


@pytest.mark.parametrize("surface", ["library", *_SURFACES])
def test_every_surface_says_it_once_and_a_second_embed_is_silent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: str,
) -> None:
    wheel = make_wheel(tmp_path, sboms={_NAME: _THEIRS})
    given = tmp_path / "given.spdx3.json"
    given.write_bytes(_NEW)
    paths = {"WHEEL": wheel, "SBOM": given}

    def embed() -> list[str]:
        if surface == "library":
            embed_wheel_sbom(wheel)
            err = capsys.readouterr().err.splitlines()
        else:
            argv = [paths.get(arg, arg) for arg in _SURFACES[surface]]
            run = run_cli(monkeypatch, capsys, *argv)
            assert run.status == 0
            err = run.err
        return [line for line in err if "conflict/held" in line]

    line = f"WARNING: ARCHIVE={wheel.name!r} {_REPLACED} [wheel-sbom-conflict/held]"
    assert embed() == [line]
    assert _embedded(wheel) != _THEIRS
    assert not embed()
