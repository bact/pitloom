# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A name no PyPI project can have: no package URL, for a dependency or the
project itself; and an sdist's ``pyproject.toml`` whose name or version an
earlier tool could not decode (U+FFFD): not stated.

See also: tests/core/test_core_metadata_text.py (the same of ``METADATA``
and ``PKG-INFO``), test_deps_enrichment_purl_license.py (the PURL itself).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import json
import logging
import tarfile
import zipfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.assemble.spdx3 import deps

_LOST = "\ufffd"


def _packages(sbom: str) -> dict[str, dict[str, Any]]:
    graph = json.loads(sbom)["@graph"]
    return {e["name"]: e for e in graph if e["type"] == "software_Package"}


def _wheel(folder: Path, headers: str) -> Path:
    path = folder / "demo-1.0-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as archive:
        text = f"Metadata-Version: 2.1\n{headers}"
        archive.writestr("demo-1.0.dist-info/METADATA", text)
    return path


def _sdist(folder: Path, project: str, pkg_info: str | None = None) -> Path:
    path = folder / "demo-1.0.tar.gz"
    files = {"pyproject.toml": f"[project]\n{project}"}
    if pkg_info is not None:
        files["PKG-INFO"] = f"Metadata-Version: 2.1\n{pkg_info}"
    with tarfile.open(path, "w:gz") as archive:
        for name, text in files.items():
            raw = text.encode()
            member = tarfile.TarInfo(f"demo-1.0/{name}")
            member.size = len(raw)
            archive.addfile(member, io.BytesIO(raw))
    return path


def _replaced(caplog: pytest.LogCaptureFixture) -> list[str]:
    said = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    return [line for line in said if "U+FFFD" in line]


def test_a_dependency_whose_name_cannot_be_read_has_no_purl(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The declaration stays as its name, and PyPI is not asked for it. One
    whose name reads, though its specifier does not, keeps its PURL."""
    asked: list[str] = []

    def spy(name: str, *_args: object, **_options: object) -> set[str]:
        asked.append(name)
        return set()

    monkeypatch.setattr(deps, "_enrich_from_pypi", spy)
    wheel = _wheel(
        tmp_path,
        "Name: demo\nVersion: 1.0\n"
        "Requires-Dist: not a requirement\nRequires-Dist: loomnone >=\n",
    )
    found = _packages(generate_wheel_sbom(wheel, offline=False))
    purls = {name: e.get("software_packageUrl") for name, e in found.items()}
    assert purls == {
        "demo": "pkg:pypi/demo@1.0",
        "not a requirement": None,
        "loomnone": "pkg:pypi/loomnone",
    }
    assert asked == ["loomnone"]


def test_a_wheel_pypi_could_not_name_has_no_purl(tmp_path: Path) -> None:
    wheel = _wheel(tmp_path, "Name: my demo\nVersion: 1.0\n")
    (package,) = _packages(generate_wheel_sbom(wheel, offline=True)).values()
    assert (package["name"], package["software_packageVersion"]) == ("my demo", "1.0")
    assert "software_packageUrl" not in package


@pytest.mark.parametrize(
    ("project", "pkg_info", "name", "version", "lost"),
    [
        (f'name="d{_LOST}"\nversion="1.0"', None, "unknown", "1.0", "name"),
        (f'name="demo"\nversion="1.{_LOST}"', None, "demo", None, "version"),
        (
            f'name="d{_LOST}"\nversion="1.{_LOST}"',
            None,
            "unknown",
            None,
            "name and version",
        ),
        (f'name="d{_LOST}"', "Version: 1.0\n", "unknown", "1.0", "name"),
        (f'version="1.{_LOST}"', "Name: demo\n", "demo", None, "version"),
        # PKG-INFO states both: what pyproject.toml holds is not used.
        (f'name="d{_LOST}"', "Name: demo\nVersion: 1.0\n", "demo", "1.0", None),
    ],
    ids=["name", "version", "both", "fills-name", "fills-version", "unused"],
)
def test_an_sdist_manifest_an_earlier_tool_replaced_is_not_stated(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    project: str,
    pkg_info: str | None,
    name: str,
    version: str | None,
    lost: str | None,
) -> None:
    sdist = _sdist(tmp_path, project, pkg_info)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        sbom = generate_project_sbom(sdist, offline=True)
    (package,) = _packages(sbom).values()
    assert package["name"] == name
    assert package.get("software_packageVersion") == version
    assert _LOST not in json.dumps(package, ensure_ascii=False)
    lines = _replaced(caplog)
    assert len(lines) == (lost is not None)
    if lost is not None:
        assert f"demo-1.0.tar.gz:pyproject.toml: {lost} holds U+FFFD" in lines[0]
