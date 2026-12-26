# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The lines about a licence that a library caller set on metadata a reader
filled, with the provenance of what the reader read."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.extract.project import read_project
from pitloom.logging_config import CODE_ATTR
from tests._license_graph import project_graph
from tests._root_licence import APACHE_TEXT, MIT_TEXT

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_SCRIPT = "tests/_license_graph.py"
_OSI = "License :: OSI Approved :: "
_MIT = f'classifiers = ["{_OSI}MIT License"]\n'


def _run(tmp_path: Path, table: str, files: dict[str, bytes], name: str) -> None:
    """An SBOM of a project whose licence a caller set."""
    for file, data in files.items():
        (tmp_path / file).write_bytes(data)
    project = f'[project]\nname = "demo"\nversion = "1.0"\n{table}'
    (tmp_path / "pyproject.toml").write_text(project, encoding="utf-8")
    metadata = read_project(tmp_path)[0]
    metadata.license_name = name
    project_graph(metadata)


def _of(caplog: pytest.LogCaptureFixture, code: str) -> list[logging.LogRecord]:
    return [r for r in caplog.records if getattr(r, CODE_ATTR, None) == code]


@pytest.mark.parametrize(
    ("table", "files", "name", "code"),
    [
        (_MIT, {"LICENSE": MIT_TEXT}, "Dual", "metadata-no-effect/no-license-named"),
        (f'license = "ISC"\n{_MIT}', {}, "Zlib", "license-conflict"),
        (f'license = {{text = "ISC"}}\n{_MIT}', {}, "Zlib", "metadata-conflict"),
    ],
    ids=["passed-over", "expression", "statements"],
)
def test_a_line_about_a_callers_licence_names_the_script(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    table: str,
    files: dict[str, bytes],
    name: str,
    code: str,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _run(tmp_path, table, files, name)
    (record,) = _of(caplog, code)
    message = record.getMessage()
    assert message.startswith(f"FILE={_SCRIPT}: ")
    assert name in message


def test_the_line_of_a_file_that_differs_has_the_callers_licence(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Not that of the file whose text the caller's licence replaced."""
    files = {"LICENSE": MIT_TEXT, "COPYING": APACHE_TEXT}
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _run(tmp_path, 'license = {file = "LICENSE"}\n', files, "ISC")
    (record,) = _of(caplog, "license-conflict/license-file")
    assert record.getMessage() == (
        "FILE=COPYING: license: the file states 'Apache-2.0', "
        f"{_SCRIPT} states 'ISC'; each is declared"
    )
