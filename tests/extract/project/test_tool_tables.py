# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``[tool.*]`` table of a build backend that is no table.

See also: test_pyproject_dynamic.py (the versions these tables give).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.extract.project import read_project
from tests._code_records import coded

pytestmark = pytest.mark.platform

_BACKENDS = {
    "pdm": "pdm.backend",
    "hatch": "hatchling.build",
    "setuptools": "setuptools.build_meta",
}


@pytest.mark.parametrize("quiet", [False, True], ids=["said", "quiet"])
@pytest.mark.parametrize(
    ("backend", "tool", "said"),
    [
        ("pdm", '[tool]\npdm = "x"', "[tool.pdm] is a string"),
        ("pdm", '[tool.pdm]\nversion = "file"', "[tool.pdm.version] is a string"),
        ("pdm", "[tool.pdm.version]\nsource = 5", "[tool.pdm.version] 'source' is"),
        ("hatch", '[tool]\nhatch = "x"', "[tool.hatch] is a string"),
        ("hatch", "[tool.hatch]\nversion = []", "[tool.hatch.version] is an array"),
        ("hatch", "[tool.hatch.version]\npath = 5", "[tool.hatch.version] 'path' is"),
        ("setuptools", '[tool]\nsetuptools = "x"', "[tool.setuptools] is a string"),
        (
            "setuptools",
            "[tool.setuptools]\ndynamic = 5",
            "[tool.setuptools.dynamic] is",
        ),
        (
            "setuptools",
            '[tool.setuptools.dynamic]\nversion = "1"',
            "[tool.setuptools.dynamic.version] is a string",
        ),
    ],
    ids=lambda value: None if "\n" in value else value.partition(" is")[0],
)
def test_one_line_names_it_and_the_read_goes_on(
    backend: str,
    tool: str,
    said: str,
    quiet: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    toml = tmp_path / "pyproject.toml"
    toml.write_text(
        f'[build-system]\nrequires = []\nbuild-backend = "{_BACKENDS[backend]}"\n'
        f'[project]\nname = "d"\ndescription = "s"\ndynamic = ["version"]\n{tool}\n',
        encoding="utf-8",
    )
    metadata = read_project(tmp_path, quiet=quiet)[0]
    assert (metadata.description, metadata.version) == ("s", None)
    assert metadata.unresolved_version is None  # no second line for the version
    lines = coded(caplog)
    assert len(lines) == (not quiet)
    for code, line in lines:
        assert code == "metadata-invalid"
        assert line.startswith(f"FILE={toml}: {said}") and line.endswith("; ignored")
