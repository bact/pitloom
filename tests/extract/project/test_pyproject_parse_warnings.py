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


def test_a_quiet_read_says_nothing_and_leaves_the_loud_read_its_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = _write(tmp_path, _TWO_LINES)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        metadata, _ = read_pyproject(path, quiet=True)
    assert metadata.description == "first line\nsecond line"
    assert not _relayed(caplog)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        read_pyproject(path)
    assert len(_relayed(caplog)) == 1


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


def _extra(key: str) -> str:
    return f'[project.optional-dependencies]\n{key} = ["x"]\n'


@pytest.mark.parametrize(
    ("body", "shown"),
    [
        (_extra('"a\\nb"'), "Invalid extra name 'a\\nb'"),
        (_extra('"a\\u001b[31mb"'), "Invalid extra name 'a\\x1b[31mb'"),
        (_extra('"a|b"'), "Invalid extra name 'a|b'"),
        (
            'license-files = ["LICENSE"]\n'
            'classifiers = ["License :: OSI Approved :: MIT License"]\n',
            "'License ::' classifiers are deprecated",
        ),
    ],
    ids=["newline", "ansi", "pipe", "classifier"],
)
def test_a_library_warning_is_one_escaped_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, body: str, shown: str
) -> None:
    (tmp_path / "LICENSE").write_bytes(b"MIT License\n")
    path = _write(tmp_path, body)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        metadata, _ = read_pyproject(path)
    assert metadata.name == "d"
    (said,) = _relayed(caplog)
    assert shown in said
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


def _run_cli(tmp_path: Path, body: str) -> tuple[int, list[str], Path]:
    """Run ``loom project`` in a child, with Python's default warning
    filters, on a project of *body*: its exit code, non-blank stderr lines
    (decoded here, line ends kept as written) and output path."""
    project = tmp_path / "px"
    project.mkdir()
    _write(project, body)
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
    return result.returncode, lines, out


def test_cli_stderr_has_only_tagged_lines(tmp_path: Path) -> None:
    """Before the relay, Python printed the warning with the library's path
    and a source line, untagged."""
    code, lines, out = _run_cli(
        tmp_path, _TWO_LINES + '[project.optional-dependencies]\n"x y" = []\n'
    )
    assert code == 0, lines
    assert all(ln.startswith(_TAGS) for ln in lines), lines
    assert not [ln for ln in lines if "site-packages" in ln or sys.prefix in ln]
    relayed = [ln for ln in lines if _KEPT in ln]
    assert len(relayed) == 2
    assert all(
        ln.endswith("); kept as written [metadata-invalid/kept]") for ln in relayed
    )
    graph = json.loads(out.read_bytes())["@graph"]
    assert {"first line\nsecond line"} <= {e.get("description") for e in graph}


def test_cli_says_a_warning_then_the_refusal(tmp_path: Path) -> None:
    """A warning given before pyproject-metadata refuses the ``[project]``
    (a URL label over 32 characters) comes first, coded, without "kept";
    the refusal keeps its own text and the exit code."""
    label = "x" * 33
    code, lines, _ = _run_cli(
        tmp_path, _TWO_LINES + f'[project.urls]\n{label} = "https://e.org"\n'
    )
    assert code == 1
    assert all(ln.startswith(_TAGS) for ln in lines), lines
    said = [ln for ln in lines if _KEPT in ln or ln.startswith("ERROR: ")]
    assert len(said) == 2, lines
    assert said[0].startswith("WARNING: ") and _SUMMARY in said[0]
    assert said[0].endswith(") [metadata-invalid]")
    assert said[1].endswith(" [metadata-invalid]")
    assert "not valid [project] metadata" in said[1] and label in said[1]
