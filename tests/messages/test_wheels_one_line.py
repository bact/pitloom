# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The wheel commands say one line for one cause, and only what they did:
nothing of an SBOM that is not made, no second line for a cause already said.

See also: tests/messages/test_wheels_surfaces_sboms.py (each SBOM message)
and tests/assemble/test_embed_refusal.py (a wheel that is refused).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from tests._wheel_fixtures import (
    DIST_INFO,
    make_wheel,
    metadata,
    run_cli,
    spdx3_sbom,
    write_wheel,
)

pytestmark = pytest.mark.platform

_NO_PROJECT = "option-missing/project-dir"
_NAME = "demo-1.0-py3-none-any.whl"
_RECORD = {f"{DIST_INFO}/RECORD": b""}
_WHEEL = {f"{DIST_INFO}/WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n"}


def _wheel(directory: Path, file: str = _NAME, name: str = "demo") -> Path:
    return write_wheel(
        directory / file,
        {
            "demo/a.py": b"",
            f"{DIST_INFO}/METADATA": metadata(name),
            **_WHEEL,
            **_RECORD,
        },
    )


def _hostile_names(directory: Path) -> Path:
    """Two members with no install location, and a renamed file."""
    return write_wheel(
        directory / "demo-1.0-1-py3-none-any.whl",
        {
            "../up.py": b"",
            "./demo/b.py": b"",
            f"{DIST_INFO}/METADATA": metadata(),
            **_WHEEL,
            **_RECORD,
        },
    )


def _unnamed(directory: Path) -> Path:
    return _wheel(directory, name="UNKNOWN")


def _renamed(directory: Path) -> Path:
    return _wheel(directory, "other-2.0-py3-none-any.whl")


@pytest.mark.parametrize(
    ("make", "generated", "given"),
    [
        (
            _hostile_names,
            [
                "archive-member-invalid",
                "archive-member-unsafe",
                _NO_PROJECT,
                "wheel-name-conflict",
            ],
            [],
        ),
        # The SBOM is of another wheel by its name: said with both.
        (_renamed, ["dist-info-conflict", _NO_PROJECT], ["dist-info-conflict"]),
    ],
    ids=["members-and-name", "other-dist-info"],
)
def test_a_given_sbom_brings_no_line_about_a_generated_one(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    make: Callable[[Path], Path],
    generated: list[str],
    given: list[str],
) -> None:
    sbom = tmp_path / "given.json"
    sbom.write_bytes(spdx3_sbom())
    wheel = make(tmp_path / "a")
    done = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--sbom", sbom)
    assert (done.status, done.codes) == (0, given)
    done = run_cli(monkeypatch, capsys, "embed-wheel", make(tmp_path / "b"))
    assert (done.status, sorted(done.codes)) == (0, generated)


@pytest.mark.parametrize("command", ["wheel", "embed-wheel"])
def test_a_placeholder_name_does_not_name_the_wheel(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
) -> None:
    output = ["-o", tmp_path / "o.json"]
    done = run_cli(monkeypatch, capsys, command, _unnamed(tmp_path), *output)
    assert done.status == 0
    assert "wheel-name-conflict" not in done.codes
    assert not any("unknown-1.0" in line for line in done.err)


def test_verify_of_a_wheel_without_metadata_says_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sbom = {f"{DIST_INFO}/sboms/s.spdx3.json": spdx3_sbom()}
    wheel = write_wheel(tmp_path / _NAME, {**_WHEEL, **_RECORD, **sbom})
    done = run_cli(monkeypatch, capsys, "verify-wheel", wheel, "--fail-on-mismatch")
    assert done.status == 0
    assert done.err == [
        f"WARNING: ARCHIVE='{_NAME}' ENTRY='{DIST_INFO}/METADATA': not in the wheel; "
        "identity unknown [dist-info-missing]",
        "INFO: verify-wheel: 1 wheel(s) hold an SBOM, 1 with a WARNING above",
    ]


def test_an_embed_in_a_wheel_without_metadata_says_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sbom = tmp_path / "given.json"
    sbom.write_bytes(spdx3_sbom())
    wheel = write_wheel(tmp_path / _NAME, {**_WHEEL, **_RECORD})
    done = run_cli(
        monkeypatch, capsys, "embed-wheel", wheel, "--sbom", sbom, "--verify"
    )
    assert (done.status, done.codes) == (0, ["dist-info-missing"])


@pytest.mark.parametrize(
    ("block", "code"),
    [
        (b"Name: foo\xff\nVersion: 1.0\n", "text-malformed/not-utf8"),
        ("Name: demo\nVersion: 1.0\n".encode("utf-16"), "text-malformed/no-headers"),
    ],
    ids=["latin-1", "utf-16"],
)
def test_a_given_sbom_keeps_the_line_about_damaged_metadata(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    block: bytes,
    code: str,
) -> None:
    sbom = tmp_path / "given.json"
    sbom.write_bytes(spdx3_sbom())
    wheel = write_wheel(
        tmp_path / _NAME, {f"{DIST_INFO}/METADATA": block, **_WHEEL, **_RECORD}
    )
    done = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--sbom", sbom)
    assert done.status == 0
    assert done.codes.count(code) == 1


def test_the_names_of_the_ambiguous_line_are_what_sbom_filename_takes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sboms = {f"s{i:02}.spdx3.json": spdx3_sbom() for i in range(12)}
    wheel = make_wheel(tmp_path, sboms=sboms)
    (line,) = run_cli(monkeypatch, capsys, "verify-wheel", wheel).err
    names = line.partition("sboms/ (")[2].partition(")")[0]
    assert names.endswith("and 2 more")
    listed = [n.strip("'") for n in names.split(", ") if n.startswith("'")]
    assert len(listed) == 10
    for name in listed[:2]:
        done = run_cli(
            monkeypatch, capsys, "verify-wheel", wheel, "--sbom-filename", name
        )
        assert done.status == 0 and not done.codes
