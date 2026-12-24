# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``scripts/extract_wheel_sbom.py``, which the release workflow
runs to copy the build hook's SBOM out of the built wheel.

See also: tests/scripts/test_extract_wheel_sbom_magika.py (its
``--require-magika`` check), tests/scripts/test_check_sbom_license.py.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

from tests.scripts._wheel_sbom import (
    SBOM_NAME,
    magika_sbom,
    record_line,
    write_wheel,
)

#: Valid JSON that re-serialising or newline translation would change.
_PAYLOAD = b'{"z": "\\u00e9 \xc3\xa9",\r\n  "@graph": [   ],\r\n\t"a": 1.50}\r\n\r\n'


@pytest.fixture(name="module")
def module_fixture(load_script: Callable[[str], ModuleType]) -> ModuleType:
    return load_script("extract_wheel_sbom")


def test_extracts_exact_bytes(module: ModuleType, tmp_path: Path) -> None:
    write_wheel(tmp_path / "dist", {SBOM_NAME: _PAYLOAD})
    wheel, sbom, digest = module.extract(
        tmp_path / "dist", tmp_path / "out", require_magika=False
    )
    assert wheel.name == "pkg-1.0-py3-none-any.whl"
    assert sbom == tmp_path / "out" / SBOM_NAME
    assert sbom.read_bytes() == _PAYLOAD
    assert digest == hashlib.sha256(_PAYLOAD).hexdigest()
    # The payload is not what a JSON round trip or newline translation gives.
    assert json.dumps(json.loads(_PAYLOAD)).encode() != _PAYLOAD
    assert _PAYLOAD.replace(b"\r\n", b"\n") != _PAYLOAD


@pytest.mark.parametrize("count", [0, 2])
def test_needs_exactly_one_wheel(
    module: ModuleType, tmp_path: Path, count: int
) -> None:
    for i in range(count):
        write_wheel(
            tmp_path / "dist", {SBOM_NAME: b"{}"}, name=f"pkg{i}-1.0-py3-none-any.whl"
        )
    (tmp_path / "dist").mkdir(exist_ok=True)
    with pytest.raises(module.ExtractError, match="one wheel"):
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=False)


def test_missing_dist_dir(module: ModuleType, tmp_path: Path) -> None:
    with pytest.raises(module.ExtractError, match="one wheel"):
        module.extract(tmp_path / "none", tmp_path / "out", require_magika=False)


@pytest.mark.parametrize(
    ("sboms", "pattern"),
    [
        ({}, "no SBOM"),
        (
            {"a.spdx3.json": b"{}", "b.spdx3.json": b"{}"},
            "SBOMs under .dist-info/sboms/",
        ),
        ({"sub/a.spdx3.json": b"{}"}, "no SBOM"),
        ({"pkg-1.0.json": b"{}"}, "safe"),
        ({"a\nb.spdx3.json": b"{}"}, "safe"),
        ({"a b.spdx3.json": b"{}"}, "safe"),
        ({"a*.spdx3.json": b"{}"}, "safe"),
        ({"a:b.spdx3.json": b"{}"}, "safe"),
        ({"a%b.spdx3.json": b"{}"}, "safe"),
        ({SBOM_NAME: b"not json"}, "not JSON"),
        ({SBOM_NAME: b'{"@graph": {}}'}, "@graph"),
    ],
)
def test_bad_sbom_member(
    module: ModuleType, tmp_path: Path, sboms: dict[str, bytes], pattern: str
) -> None:
    write_wheel(tmp_path / "dist", sboms)
    with pytest.raises(module.ExtractError, match=pattern):
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=False)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    ("record", "has_record"),
    [
        (lambda arc, data: None if "sboms/" in arc else record_line(arc, data), True),
        (
            lambda arc, data: (
                record_line(arc, data + b" ")
                if "sboms/" in arc
                else record_line(arc, data)
            ),
            True,
        ),
        (lambda arc, data: f"{arc},,", True),
        (record_line, False),
    ],
    ids=["no-entry", "wrong-hash", "empty-hash", "no-record"],
)
def test_record_must_match(
    module: ModuleType,
    tmp_path: Path,
    record: Callable[[str, bytes], str | None],
    has_record: bool,
) -> None:
    write_wheel(
        tmp_path / "dist", {SBOM_NAME: _PAYLOAD}, record=record, has_record=has_record
    )
    with pytest.raises(module.ExtractError, match="RECORD"):
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=False)
    assert not (tmp_path / "out").exists()


def _run(scripts_dir: Path, *args: str | Path) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, str(scripts_dir / "extract_wheel_sbom.py"), *map(str, args)],
        capture_output=True,
        check=False,
    )


def test_cli_success_and_github_output(scripts_dir: Path, tmp_path: Path) -> None:
    wheel = write_wheel(tmp_path / "dist", {SBOM_NAME: _PAYLOAD})
    github_output = tmp_path / "output.txt"
    github_output.write_bytes(b"earlier=1\n")
    digest = hashlib.sha256(_PAYLOAD).hexdigest()
    sbom = tmp_path / "out" / SBOM_NAME

    result = _run(
        scripts_dir,
        tmp_path / "dist",
        tmp_path / "out",
        "--github-output",
        github_output,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.decode().splitlines() == [
        f"WHEEL={wheel} SBOM={sbom} SHA256={digest}"
    ]
    assert result.stderr == b""
    assert (
        github_output.read_bytes()
        == (
            f"earlier=1\nwheel-path={wheel}\nsbom-name={SBOM_NAME}\n"
            f"sbom-path={sbom}\nsbom-sha256={digest}\n"
        ).encode()
    )
    assert sbom.read_bytes() == _PAYLOAD


def test_cli_failure_and_usage(scripts_dir: Path, tmp_path: Path) -> None:
    write_wheel(tmp_path / "dist", {SBOM_NAME: b"{}"})
    github_output = tmp_path / "output.txt"
    failed = _run(
        scripts_dir,
        tmp_path / "dist",
        tmp_path / "out",
        "--require-magika",
        "--github-output",
        github_output,
    )
    assert failed.returncode == 1
    assert failed.stdout == b""
    assert failed.stderr.decode().startswith("ERROR: ")
    assert not github_output.exists()
    assert _run(scripts_dir, tmp_path / "dist").returncode == 2


def test_cli_reports_os_errors(scripts_dir: Path, tmp_path: Path) -> None:
    write_wheel(tmp_path / "dist", {SBOM_NAME: _PAYLOAD})
    (tmp_path / "file").write_bytes(b"")
    blocked_out = _run(scripts_dir, tmp_path / "dist", tmp_path / "file" / "out")
    bad_output = _run(
        scripts_dir,
        tmp_path / "dist",
        tmp_path / "out",
        "--github-output",
        tmp_path / "missing" / "output.txt",
    )
    for result in (blocked_out, bad_output):
        assert result.returncode == 1
        assert result.stderr.decode().startswith("ERROR: ")
        assert b"Traceback" not in result.stderr


def test_extracted_sbom_matches_license_checker_read(
    module: ModuleType,
    load_script: Callable[[str], ModuleType],
    tmp_path: Path,
) -> None:
    """Drift guard: the licence check reads the wheel's SBOM the same way."""
    wheel = write_wheel(tmp_path / "dist", {SBOM_NAME: magika_sbom()})
    _, sbom, _ = module.extract(
        tmp_path / "dist", tmp_path / "out", require_magika=True
    )
    checker = load_script("check_sbom_license")
    assert checker.load_sbom(wheel) == json.loads(sbom.read_bytes())
