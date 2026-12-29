# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An embed that wrote its wheel and then failed says that the wheel holds the
new SBOM; one that failed before says nothing of the kind.

See also: ``tests/cli/test_validation_not_run.py`` (a check that cannot run).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.embed import embed_wheel_sbom
from tests._wheel_fixtures import make_wheel, run_cli

pytestmark = pytest.mark.platform

_KEPT = (
    "ARCHIVE='{name}': the new SBOM was written into the wheel; the failure "
    "after that does not undo it"
)


@pytest.mark.parametrize("command", [["embed-wheel"], ["wheel", "--embed"]])
@pytest.mark.parametrize("fails", ["copy", "wheel"])
def test_a_copy_that_cannot_be_written(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
    fails: str,
) -> None:
    """The line only where the wheel was written: not for a wheel refused."""
    wheel = make_wheel(tmp_path)
    if fails == "wheel":
        wheel.write_bytes(b"no archive")
    before = wheel.read_bytes()
    copy = tmp_path / "none" / "x.json"
    done = run_cli(monkeypatch, capsys, *command, wheel, "--offline", "-o", copy)
    kept = f"INFO: {_KEPT.format(name=wheel.name)}"
    assert done.status == 1
    assert (wheel.read_bytes() != before) is (fails == "copy")
    assert done.err.count(kept) == (fails == "copy")
    assert ("file-unwritable" in done.codes) is (fails == "copy")


def test_the_library_says_it_too(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    wheel = make_wheel(tmp_path)
    with caplog.at_level(logging.INFO), pytest.raises(OSError):
        embed_wheel_sbom(wheel, output_path=tmp_path / "none" / "x.json")
    assert caplog.messages.count(_KEPT.format(name=wheel.name)) == 1


def test_ctrl_c_in_a_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The run ends as interrupted, and says what it had done."""

    def stop(*_: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr("pitloom.cli.commands.embed_wheel._check_location", stop)
    wheel = make_wheel(tmp_path)
    done = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--offline", "--verify")
    assert done.status == 130
    assert done.err.count(f"INFO: {_KEPT.format(name=wheel.name)}") == 1
    assert done.codes[-1] == "interrupted"
