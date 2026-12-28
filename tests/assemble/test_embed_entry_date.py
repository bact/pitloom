# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The date of the ZIP entries an embed writes: the creation date the run
pins, else ``SOURCE_DATE_EPOCH``, else the date of the wheel's ``RECORD``.

See also: test_embed_internals.py (the range a ZIP date can hold).
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from pitloom._embed_wheel import embed_sbom_in_wheel
from pitloom.messages import code_of
from tests._wheel_fixtures import DIST_INFO, make_wheel, run_cli, spdx3_sbom

pytestmark = pytest.mark.platform

_Date = tuple[int, int, int, int, int, int]
_OF_RECORD: _Date = (2020, 1, 1, 0, 0, 0)  # as make_wheel dates each member
_OF_EPOCH: _Date = (2023, 11, 14, 22, 13, 20)
_OF_FLAG: _Date = (2022, 2, 2, 2, 2, 2)
_FLAG = ["--creation-datetime", "2022-02-02T09:02:02+07:00"]


def _dates(wheel: Path) -> set[_Date]:
    """The dates of the entries written: the SBOM's and ``RECORD``'s."""
    with zipfile.ZipFile(wheel) as zf:
        return {
            info.date_time
            for info in zf.infolist()
            if info.filename.startswith((f"{DIST_INFO}/sboms/", f"{DIST_INFO}/RECORD"))
        }


def _created(wheel: Path) -> str:
    with zipfile.ZipFile(wheel) as zf:
        (name,) = [n for n in zf.namelist() if "/sboms/" in n]
        graph = json.loads(zf.read(name))["@graph"]
    return next(str(e["created"]) for e in graph if e["type"] == "CreationInfo")


@pytest.mark.parametrize("command", [["embed-wheel"], ["wheel", "--embed"]])
@pytest.mark.parametrize(
    "case",
    [
        (None, [], _OF_RECORD),
        ("1700000000", [], _OF_EPOCH),
        ("1700000000", _FLAG, _OF_FLAG),
        (None, _FLAG, _OF_FLAG),
    ],
    ids=["neither", "epoch", "both", "flag"],
)
def test_the_entry_date_follows_the_cascade_of_the_sbom(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
    case: tuple[str | None, list[str], _Date],
) -> None:
    epoch, flag, expected = case
    if epoch is None:
        monkeypatch.delenv("SOURCE_DATE_EPOCH", raising=False)
    else:
        monkeypatch.setenv("SOURCE_DATE_EPOCH", epoch)
    wheel = make_wheel(tmp_path)
    argv = [*command, *flag, "-o", tmp_path / "o.json", wheel]
    assert run_cli(monkeypatch, capsys, *argv).status == 0
    assert _dates(wheel) == {expected}
    if expected != _OF_RECORD:
        year, month, day, hour, minute, second = expected
        assert _created(wheel) == (
            f"{year}-{month:02}-{day:02}T{hour:02}:{minute:02}:{second:02}Z"
        )
        first = wheel.read_bytes()  # a second embed changes no byte
        assert run_cli(monkeypatch, capsys, *argv).status == 0
        assert wheel.read_bytes() == first


def test_the_date_of_the_project_settings_dates_the_entry_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n'
        '[tool.pitloom.creation]\ncreation-datetime = "2022-02-02T02:02:02Z"\n',
        encoding="utf-8",
    )
    wheel = make_wheel(tmp_path / "dist")
    done = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--project-dir", tmp_path)
    assert done.status == 0
    assert _dates(wheel) == {_OF_FLAG} and _created(wheel) == "2022-02-02T02:02:02Z"


def test_a_given_sbom_is_dated_by_the_epoch_and_keeps_its_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "0")
    given = tmp_path / "given.json"
    given.write_bytes(spdx3_sbom())
    wheel = make_wheel(tmp_path)
    done = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--sbom", given)
    assert done.status == 0 and _dates(wheel) == {(1980, 1, 1, 0, 0, 0)}
    assert done.err == [
        f"INFO: ARCHIVE='{wheel.name}': SBOM entry dated 1980-01-01, the earliest a "
        "ZIP archive can record; the dates in the SBOM are not changed "
        "[datetime-not-recordable]"
    ]
    with zipfile.ZipFile(wheel) as zf:
        assert zf.read(f"{DIST_INFO}/sboms/demo-1.0.spdx3.json") == spdx3_sbom()


@pytest.mark.parametrize("value", ["yesterday", 20220202], ids=["text", "type"])
def test_a_bad_creation_datetime_is_refused_first(tmp_path: Path, value: Any) -> None:
    wheel = make_wheel(tmp_path)
    before = wheel.read_bytes()
    with pytest.raises((TypeError, ValueError)) as caught:
        embed_sbom_in_wheel(wheel, b"{}", creation_datetime=value)
    assert code_of(caught.value) == "option-invalid"
    assert "creation_datetime" in str(caught.value) and wheel.read_bytes() == before
