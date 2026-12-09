# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What pyproject-metadata warns about a ``[project]`` it keeps (a
description of several lines, an invalid extra name) reaches stderr as one
coded ``WARNING:`` per file and text, never in Python's own format.

The suite runs with ``filterwarnings = ["error"]``, under which an
unrelayed warning is raised and the project refused; a plain run prints it.
The relay puts its own ``always`` filter first, so both take one path: the
in-process tests here run under ``error``, the CLI test in a child with no
``-W`` and no ``PYTHONWARNINGS`` (Python's default filters).

See also: ``tests/extract/project/test_pyproject_parse_edges.py``.
"""

from __future__ import annotations

import json
import logging
import subprocess  # nosec B404
import sys
from pathlib import Path

import pytest
from pyproject_metadata import StandardMetadata

import pitloom
from pitloom.assemble import generate_project_sbom
from pitloom.extract.project.hatchling import metadata_from_hatchling
from pitloom.extract.project.pyproject import read_pyproject
from tests._code_records import coded
from tests.build_and_read_shared import pitloom_subprocess_env

from ..conftest import _fake_hatch_metadata

pytestmark = pytest.mark.platform

_TWO_LINES = 'description = """first line\nsecond line"""\n'
_SUMMARY = 'one-line summary "project.description"'
_KEPT = ": [project] value pyproject-metadata warns about ("
_TAGS = ("ERROR: ", "WARNING: ", "INFO: ")


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "pyproject.toml"
    path.write_bytes(f'[project]\nname = "d"\nversion = "1"\n{body}'.encode())
    return path


def _relayed(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The text of each ``metadata-invalid/kept`` WARNING the relay said."""
    return [
        message
        for code, message in coded(caplog)
        if code == "metadata-invalid/kept" and _KEPT in message
    ]


def test_a_two_line_description_is_kept_and_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Under ``filterwarnings = error`` the project is read, not refused; a
    second read of the same file says nothing more."""
    path = _write(tmp_path, _TWO_LINES)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        metadata, _ = read_pyproject(path)
        read_pyproject(path)
    assert metadata.description == "first line\nsecond line"
    said = _relayed(caplog)
    assert len(said) == 1
    assert _SUMMARY in said[0]
    assert "site-packages" not in said[0] and "validate()" not in said[0]


def test_a_quiet_read_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = _write(tmp_path, _TWO_LINES)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        metadata, _ = read_pyproject(path, quiet=True)
    assert metadata.description == "first line\nsecond line"
    assert not _relayed(caplog)


def test_the_licence_retry_says_it_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The retry after the PEP 639 classifier conflict is relayed too."""
    path = _write(
        tmp_path,
        _TWO_LINES
        + 'license = "MIT"\n'
        + 'classifiers = ["License :: OSI Approved :: MIT License"]\n',
    )
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        metadata, _ = read_pyproject(path)
    assert metadata.license_name == "MIT"
    assert [_SUMMARY in m for m in _relayed(caplog)] == [True]


@pytest.mark.parametrize(
    ("key", "shown"),
    [
        ('"a\\nb"', "'a\\nb'"),
        ('"a\\u001b[31mb"', "'a\\x1b[31mb'"),
        ('"a|b"', "'a|b'"),
    ],
    ids=["newline", "ansi", "pipe"],
)
def test_an_invalid_extra_name_is_one_escaped_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, key: str, shown: str
) -> None:
    path = _write(tmp_path, f'[project.optional-dependencies]\n{key} = ["x"]\n')
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        metadata, _ = read_pyproject(path)
    assert metadata.name == "d"
    (said,) = _relayed(caplog)
    assert f"Invalid extra name {shown}" in said
    assert "\n" not in said and "\x1b" not in said


def test_the_library_api_says_it_and_writes_the_description(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _write(tmp_path, _TWO_LINES)
    out = tmp_path / "sbom.json"
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        generate_project_sbom(tmp_path, output_path=out)
    assert len(_relayed(caplog)) == 1
    graph = json.loads(out.read_bytes())["@graph"]
    assert {"first line\nsecond line"} <= {e.get("description") for e in graph}


def test_the_hook_takes_hatchlings_metadata_not_pyproject_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The Hatchling hook maps Hatchling's resolved metadata
    (:func:`metadata_from_hatchling`): pyproject-metadata is never asked,
    so it has nothing to relay."""
    _write(tmp_path, _TWO_LINES)
    calls: list[object] = []

    def spy(*args: object, **_kwargs: object) -> object:
        calls.append(args)
        raise AssertionError("pyproject-metadata asked")

    monkeypatch.setattr(StandardMetadata, "from_pyproject", spy)
    hatch = _fake_hatch_metadata(core={"description": "first line\nsecond line"})
    metadata = metadata_from_hatchling(hatch, tmp_path)
    assert metadata.description == "first line\nsecond line"
    assert not calls


def test_cli_stderr_has_only_tagged_lines(tmp_path: Path) -> None:
    """The real entry point in a child with Python's default warning
    filters: before the relay, Python printed the warning with the
    library's path and a source line, untagged."""
    project = tmp_path / "px"
    project.mkdir()
    _write(project, _TWO_LINES + '[project.optional-dependencies]\n"x y" = []\n')
    env = pitloom_subprocess_env()
    env.pop("PYTHONWARNINGS", None)
    probe = subprocess.run(  # nosec B603
        [sys.executable, "-c", "import pitloom; print(pitloom.__file__)"],
        capture_output=True,
        env=env,
        check=True,
        timeout=60,
    )
    here = Path(pitloom.__file__).resolve()
    assert Path(probe.stdout.decode().strip()).resolve() == here
    out = tmp_path / "out.json"
    result = subprocess.run(  # nosec B603
        [sys.executable, "-m", "pitloom", "project", str(project), "--offline"]
        + ["--creation-datetime", "2026-01-01T00:00:00Z", "-o", str(out)],
        capture_output=True,
        env=env,
        check=False,
        timeout=300,
    )
    lines = [ln for ln in result.stderr.decode("utf-8").splitlines() if ln]
    assert result.returncode == 0, lines
    assert all(ln.startswith(_TAGS) for ln in lines), lines
    assert not [ln for ln in lines if "site-packages" in ln or sys.prefix in ln]
    relayed = [ln for ln in lines if _KEPT in ln]
    assert len(relayed) == 2
    assert all(
        ln.endswith("); kept as written [metadata-invalid/kept]") for ln in relayed
    )
    graph = json.loads(out.read_bytes())["@graph"]
    assert {"first line\nsecond line"} <= {e.get("description") for e in graph}
