# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project's licence field and ``License ::`` classifiers, through each
reader of core metadata.

See also: :mod:`tests.assemble.test_license_elements_classifier` and
:mod:`tests.assemble.test_license_one_source`.
"""

from __future__ import annotations

import email
import json
from collections.abc import Callable
from functools import partial
from pathlib import Path

from pitloom.core.project import ProjectMetadata
from pitloom.extract._core_metadata import (
    archive_metadata_source,
    folder_metadata_source,
)
from pitloom.extract.project import read_project
from pitloom.extract.project.installed import _parse_installed_metadata
from pitloom.extract.project.sdist import read_sdist
from pitloom.extract.wheel import _populate_metadata_from_email
from tests._license_graph import hook_metadata
from tests.assemble.conftest import _make_sdist

_CORE = "Metadata-Version: 2.4\nName: demo\nVersion: 1.0.0\n"


def _metadata_text(
    license_name: str | None, classifiers: list[str], field: str = "License"
) -> str:
    lines = [f"{field}: {license_name}"] if license_name else []
    return _CORE + "".join(
        f"{line}\n" for line in lines + [f"Classifier: {c}" for c in classifiers]
    )


def _from_wheel(
    license_name: str | None, classifiers: list[str], _tmp: Path, field: str = "License"
) -> ProjectMetadata:
    metadata = ProjectMetadata(name="demo")
    _populate_metadata_from_email(
        metadata,
        metadata.provenance,
        email.message_from_string(_metadata_text(license_name, classifiers, field)),
        archive_metadata_source("METADATA", "demo.whl", "wheel METADATA"),
    )
    return metadata


def _from_sdist(
    license_name: str | None, classifiers: list[str], tmp: Path, field: str = "License"
) -> ProjectMetadata:
    text = _metadata_text(license_name, classifiers, field)
    sdist = _make_sdist(tmp, members={"PKG-INFO": text.encode()})
    return read_sdist(sdist, read_config=False).metadata


def _from_installed(
    license_name: str | None, classifiers: list[str], _tmp: Path, field: str = "License"
) -> ProjectMetadata:
    return _parse_installed_metadata(
        email.message_from_string(_metadata_text(license_name, classifiers, field)),
        folder_metadata_source("METADATA", "demo-1.0.0.dist-info"),
    )


def _pyproject(tmp: Path, licence: str | None, classifiers: list[str]) -> None:
    """``pyproject.toml`` with ``license = <licence>`` (TOML) and the
    classifiers."""
    stated = f"license = {licence}\n" if licence else ""
    (tmp / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0.0"\n'
        f"{stated}classifiers = {json.dumps(classifiers)}\n",
        encoding="utf-8",
    )


def _from_pyproject(
    license_name: str | None, classifiers: list[str], tmp: Path
) -> ProjectMetadata:
    text = license_name and f"{{text = {json.dumps(license_name)}}}"
    _pyproject(tmp, text, classifiers)
    return read_project(tmp, include_installed_metadata=False)[0]


def _from_setup_cfg(
    license_name: str | None, classifiers: list[str], tmp: Path
) -> ProjectMetadata:
    licence = f"license = {license_name}\n" if license_name else ""
    listed = "".join(f"\n    {c}" for c in classifiers)
    (tmp / "setup.cfg").write_text(
        f"[metadata]\nname = demo\nversion = 1.0.0\n{licence}classifiers ={listed}\n",
        encoding="utf-8",
    )
    return read_project(tmp, include_installed_metadata=False)[0]


def _from_pyproject_string(
    license_name: str | None, classifiers: list[str], tmp: Path
) -> ProjectMetadata:
    """The PEP 639 string form: ``license = "UNKNOWN"`` beside a classifier
    is a conflict for ``pyproject-metadata``, recovered without a drop."""
    _pyproject(tmp, license_name and json.dumps(license_name), classifiers)
    return read_project(tmp, include_installed_metadata=False)[0]


def _from_hook(
    license_name: str | None, classifiers: list[str], tmp: Path
) -> ProjectMetadata:
    """The Hatchling build hook's reader, on the same ``pyproject.toml``."""
    _from_pyproject(license_name, classifiers, tmp)
    return hook_metadata(tmp)


def _from_setup_py(
    license_name: str | None, classifiers: list[str], tmp: Path
) -> ProjectMetadata:
    licence = f"    license={license_name!r},\n" if license_name else ""
    (tmp / "setup.py").write_text(
        "from setuptools import setup\n"
        f"setup(\n    name='demo',\n    version='1.0.0',\n{licence}"
        f"    classifiers={classifiers!r},\n)\n",
        encoding="utf-8",
    )
    return read_project(tmp, include_installed_metadata=False)[0]


#: A project's metadata from a licence field and classifiers.
Reader = Callable[[str | None, list[str], Path], ProjectMetadata]

READERS: dict[str, Reader] = {
    "wheel": _from_wheel,
    "sdist": _from_sdist,
    "installed": _from_installed,
    "pyproject": _from_pyproject,
    "pyproject-string": _from_pyproject_string,
    "hook": _from_hook,
    "setup.cfg": _from_setup_cfg,
    "setup.py": _from_setup_py,
}


def from_poetry(
    license_name: str | None, classifiers: list[str], tmp: Path
) -> ProjectMetadata:
    stated = f"license = {json.dumps(license_name)}\n" if license_name else ""
    (tmp / "pyproject.toml").write_text(
        '[tool.poetry]\nname = "demo"\nversion = "1.0.0"\n'
        f"{stated}classifiers = {json.dumps(classifiers)}\n",
        encoding="utf-8",
    )
    return read_project(tmp, include_installed_metadata=False)[0]


def _from_hook_string(
    license_name: str | None, classifiers: list[str], tmp: Path
) -> ProjectMetadata:
    _pyproject(tmp, license_name and json.dumps(license_name), classifiers)
    return hook_metadata(tmp)


#: The readers of a field of SPDX license expressions (PEP 639): neither
#: setuptools' own files nor Poetry's table has one.
EXPRESSION_READERS: dict[str, Reader] = {
    "wheel": partial(_from_wheel, field="License-Expression"),
    "sdist": partial(_from_sdist, field="License-Expression"),
    "installed": partial(_from_installed, field="License-Expression"),
    "pyproject-string": _from_pyproject_string,
    "hook-string": _from_hook_string,
}
