# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A PDM version source left to a build: PDM's own line is said only when no
source states a version.

See also: ``test_unresolved_version.py`` (other backends) and ``test_pdm.py``.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.__main__ import main
from pitloom.assemble import generate_project_sbom
from pitloom.core.build_options import BuildOptions
from pitloom.extract.project import read_project
from pitloom.logging_config import CODE_ATTR

pytestmark = pytest.mark.platform

_PDM = (
    '[build-system]\nbuild-backend = "pdm.backend"\n'
    '[project]\nname = "demo"\ndynamic = ["version"]\n'
)
_PKG_INFO = "Metadata-Version: 2.4\nName: demo\nVersion: 3.3\n"


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if getattr(record, CODE_ATTR, None) == "dynamic-field-needs-build"
    ]


@pytest.mark.parametrize(
    "beside",
    [
        pytest.param({}, id="no-source"),
        pytest.param({"PKG-INFO": _PKG_INFO}, id="unpacked-sdist"),
        pytest.param({"demo.egg-info/PKG-INFO": _PKG_INFO}, id="installed-metadata"),
    ],
)
@pytest.mark.parametrize(
    ("table", "text"),
    [
        pytest.param(
            'source = "call"\ngetter = "demo:get"\n',
            "source call is not resolvable without running project code",
            id="call",
        ),
        pytest.param(
            'source = "scm"\nversion_format = "demo:write"\n',
            "source scm with version_format is not resolved without {option}, as",
            id="format",
        ),
        pytest.param(
            'source = "file"\npath = "demo/__init__.py"\npattern = "v(.+)"\n',
            "source file with a pattern of the project's own is not resolved "
            "without {option}, as",
            id="pattern",
        ),
    ],
)
@pytest.mark.parametrize("cli", [False, True], ids=["library", "cli"])
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_pdm_source_left_to_a_build_is_said_only_if_no_source_states_a_version(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    beside: dict[str, str],
    table: str,
    text: str,
    cli: bool,
) -> None:
    """In PDM's own line, once; a read alone, quiet or not, says none."""
    monkeypatch.delenv("PDM_BUILD_SCM_VERSION", raising=False)
    files = {"pyproject.toml": f"{_PDM}[tool.pdm.version]\n{table}"}
    files["demo/__init__.py"] = ""
    folder = tmp_path / "p"
    for name, content in (files | beside).items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(content, encoding="utf-8")
    out = tmp_path / "a.json"
    with caplog.at_level(logging.INFO):
        for quiet in (False, True):
            metadata, _, _ = read_project(folder, quiet=quiet, allow_build=False)
            assert metadata.version == ("3.3" if beside else None)
        assert not _said(caplog)
        for _ in range(2):
            if cli:
                argv = ["loom", "project", str(folder), "--offline", "-o", str(out)]
                monkeypatch.setattr("sys.argv", argv)
                assert main() == 0
            else:
                generate_project_sbom(
                    folder,
                    output_path=out,
                    offline=True,
                    build_options=BuildOptions(allow=False),
                )
    assert ('"3.3"' in out.read_text("utf-8")) is bool(beside)
    lines = _said(caplog)
    assert len(lines) == (0 if beside else 1)
    text = text.format(option="--allow-build" if cli else "BuildOptions.allow")
    head = f"FILE={folder / 'pyproject.toml'}: PDM version {text}"
    assert all(line.startswith(head) for line in lines)
