# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The project-metadata writers build typed claims and write today's exact
entries (wiring step 4, PR 4.1: no output changes).

Two checks per site. The helper a writer calls is compared with the old
builders (``provenance_source``, ``provenance_segment``) called exactly as
the writer called them before, hostile text included. The reader is run
on a small project (the real call shape) and its entries are compared with
the literal strings the inventory of the step lists. A drift guard holds
the CLI reader and the Hatchling hook route to the same ``Field`` texts.

See also: tests/core/test_legacy_entry.py (the content-fact writers).
"""

from __future__ import annotations

import email
import email.message
from collections.abc import Callable
from pathlib import Path

import hatchling.metadata.core as hatchling_metadata_core
import pytest
from hatchling.plugin.manager import PluginManager

from pitloom.core import claim as cm
from pitloom.core.field_origin import FieldOrigin, field_provenance
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import LegacyForm
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.extract._core_metadata import core_metadata_entry, core_metadata_source
from pitloom.extract.project._pyproject_fields import backend_entry, pyproject_entry
from pitloom.extract.project._sdist_pyproject import PYPROJECT_NAME_SOURCE
from pitloom.extract.project._setup_cfg_directives import (
    directive_source,
    version_file_claim,
)
from pitloom.extract.project.hatchling import metadata_from_hatchling
from pitloom.extract.project.installed import _parse_installed_metadata
from pitloom.extract.project.poetry import POETRY_AUTHORS_SOURCE
from pitloom.extract.project.pyproject import read_pyproject
from pitloom.extract.project.sdist import _parse_pkg_info
from pitloom.extract.project.setuptools import read_setuptools
from pitloom.extract.wheel import _populate_metadata_from_email

pytestmark = pytest.mark.platform

_HOSTILE = "a | Field: forged\nb"
_PY = "Source: pyproject.toml"


def _old_field(label: str, field: str) -> str:
    return provenance_segment(provenance_source(label), "Field", field)


def _old_method(label: str, method: str) -> str:
    return provenance_segment(provenance_source(label), "Method", method)


# (new, old): the helper a writer calls, the old builders as it called them.
_HELPERS: dict[str, tuple[Callable[[], str], Callable[[], str]]] = {
    "pyproject-key": (
        lambda: pyproject_entry("name", "project.name"),
        lambda: _old_field("pyproject.toml", "project.name"),
    ),
    "pyproject-hostile-key": (
        lambda: pyproject_entry("urls", _HOSTILE),
        lambda: _old_field("pyproject.toml", _HOSTILE),
    ),
    "origin-joint-label": (
        lambda: field_provenance(
            FieldOrigin("setup.py, setup.cfg", "a, b"), "dependencies"
        ),
        lambda: _old_field("setup.py, setup.cfg", "a, b"),
    ),
    "origin-backend": (
        lambda: field_provenance(
            FieldOrigin("Hatchling build backend", "project.dependencies"),
            "dependencies",
            cm.KIND_BUILD_BACKEND,
        ),
        lambda: _old_field("Hatchling build backend", "project.dependencies"),
    ),
    "origin-hostile-file": (
        lambda: field_provenance(FieldOrigin(_HOSTILE, "k"), "dependencies"),
        lambda: _old_field(_HOSTILE, "k"),
    ),
    "flit": (
        lambda: backend_entry("version", LegacyForm("flit_dynamic_metadata")),
        lambda: f"{_PY} | Method: flit_dynamic_metadata",
    ),
    "pdm-file": (
        lambda: backend_entry("version", LegacyForm("pdm_dynamic_version(file)")),
        lambda: _old_method("pyproject.toml", "pdm_dynamic_version(file)"),
    ),
    "pdm-scm": (
        lambda: backend_entry("version", LegacyForm("pdm_dynamic_version(scm)")),
        lambda: _old_method("pyproject.toml", "pdm_dynamic_version(scm)"),
    ),
    "attr": (
        lambda: directive_source("pkg/__init__.py", "attr_directive"),
        lambda: _old_method("pkg/__init__.py", "attr_directive"),
    ),
    "file": (
        lambda: directive_source("./VERSION", "file_directive"),
        lambda: _old_method("VERSION", "file_directive"),
    ),
    "scan-hostile": (
        lambda: directive_source("src/a|b/__about__.py", "dynamic_extraction"),
        lambda: _old_method("src/a|b/__about__.py", "dynamic_extraction"),
    ),
    "core-metadata": (
        lambda: core_metadata_entry(
            "name", core_metadata_source("sdist PKG-INFO", "x.tgz")
        ),
        lambda: provenance_source("sdist PKG-INFO", file="x.tgz"),
    ),
    "core-metadata-hostile": (
        lambda: core_metadata_entry("name", core_metadata_source(_HOSTILE, _HOSTILE)),
        lambda: provenance_source(_HOSTILE, file=_HOSTILE),
    ),
    "core-metadata-no-file": (
        lambda: core_metadata_entry("name", core_metadata_source("p.egg-info")),
        lambda: "Source: p.egg-info",
    ),
}


@pytest.mark.parametrize("case", sorted(_HELPERS))
def test_a_writers_helper_writes_the_old_string(case: str) -> None:
    new, old = _HELPERS[case]
    assert new() == old()


def test_the_literal_constants_are_todays_strings() -> None:
    assert PYPROJECT_NAME_SOURCE == f"{_PY} | Field: project.name"
    assert POETRY_AUTHORS_SOURCE == f"{_PY} | Field: tool.poetry.authors"
    assert UNKNOWN_VERSION == "unknown"


@pytest.mark.parametrize(
    ("method", "method_class", "technique"),
    [
        ("attr_directive", cm.PARSED, "module-attribute"),
        ("dynamic_extraction", cm.PARSED, "module-attribute"),
        ("file_directive", None, "file-directive"),
    ],
)
def test_a_version_file_claim_fits_its_legacy_row(
    method: str, method_class: str | None, technique: str
) -> None:
    claim = version_file_claim("v.py", method)
    assert (claim.method, claim.technique, claim.kind) == (
        method_class,
        technique,
        cm.KIND_PACKAGE_FILE,
    )
    assert not cm.claim_problems(claim)


def test_a_claim_that_fits_no_legacy_row_is_refused() -> None:
    """The check is live: a backend claim (``read``) under a ``parsed``
    method word."""
    with pytest.raises(InternalError, match="legacy method"):
        backend_entry("version", LegacyForm("attr_directive"))


def _write(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).write_text(text, encoding="utf-8")
    return root


_PROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0"
description = "d"
readme = "README.md"
requires-python = ">=3.10"
keywords = ["k"]
authors = [{name = "A"}]
dependencies = ["requests"]
urls = {Homepage = "https://h.example"}

[project.optional-dependencies]
x = ["rich"]
"""

_PROJECT_ENTRIES = {
    "name": f"{_PY} | Field: project.name",
    "version": f"{_PY} | Field: project.version",
    "description": f"{_PY} | Field: project.description",
    "urls": f"{_PY} | Field: project.urls",
    "dependencies": (
        f"{_PY} | Field: project.dependencies, project.optional-dependencies"
    ),
    "authors": f"{_PY} | Field: project.authors",
    "keywords": f"{_PY} | Field: project.keywords",
    "readme": f"{_PY} | Field: project.readme",
    "requires_python": f"{_PY} | Field: project.requires-python",
}


def _project_entries(root: Path) -> dict[str, str]:
    _write(root, {"pyproject.toml": _PROJECT, "README.md": "r"})
    return read_pyproject(root / "pyproject.toml")[0].provenance


_POETRY = """\
[tool.poetry]
name = "demo"
version = "1.0"
description = "d"
readme = "README.md"
authors = ["A <a@x.org>"]
keywords = ["k"]
homepage = "https://h.example"

[tool.poetry.dependencies]
python = ">=3.10"
requests = "*"
"""

_POETRY_ENTRIES = {
    "name": f"{_PY} | Field: tool.poetry.name",
    "version": f"{_PY} | Field: tool.poetry.version",
    "description": f"{_PY} | Field: tool.poetry.description",
    "readme": f"{_PY} | Field: tool.poetry.readme",
    "authors": f"{_PY} | Field: tool.poetry.authors",
    "urls": f"{_PY} | Field: tool.poetry.homepage/repository/documentation",
    "dependencies": f"{_PY} | Field: tool.poetry.dependencies",
    "requires_python": f"{_PY} | Field: tool.poetry.dependencies.python",
    "keywords": f"{_PY} | Field: tool.poetry.keywords",
}


def _poetry_entries(root: Path) -> dict[str, str]:
    _write(root, {"pyproject.toml": _POETRY, "README.md": "r"})
    return read_pyproject(root / "pyproject.toml")[0].provenance


_CFG = """\
[metadata]
name = demo
version = 1.0
description = d
author_email = a@x.org
url = https://h.example
keywords = k

[options]
python_requires = >=3.10
install_requires = requests
"""

_CFG_ENTRIES = {
    "name": "Source: setup.cfg | Field: metadata.name",
    "version": "Source: setup.cfg | Field: metadata.version",
    "description": "Source: setup.cfg | Field: metadata.description",
    "requires_python": "Source: setup.cfg | Field: options.python_requires",
    "keywords": "Source: setup.cfg | Field: metadata.keywords",
    "dependencies": "Source: setup.cfg | Field: options.install_requires",
    "authors": "Source: setup.cfg | Field: metadata.author/author_email",
    "urls": "Source: setup.cfg | Field: metadata.url/project_urls",
}

# Each keyword joins a setup.cfg option of the same field: two-file entries.
_SETUP_PY = (
    "from setuptools import setup\n"
    'setup(name="demo", author="B", project_urls={"D": "u"})\n'
)

_JOINT_ENTRIES = {
    **_CFG_ENTRIES,
    "name": "Source: setup.py | Field: setup(name=...)",
    "authors": (
        "Source: setup.py, setup.cfg | "
        "Field: setup(author=...), metadata.author/author_email"
    ),
    "urls": (
        "Source: setup.py, setup.cfg | Field: setup(url=...), metadata.url/project_urls"
    ),
}


def _setuptools_entries(files: dict[str, str]) -> Callable[[Path], dict[str, str]]:
    def read(root: Path) -> dict[str, str]:
        return read_setuptools(_write(root, files), quiet=True)[0].provenance

    return read


_PKG_INFO = (
    "Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nSummary: d\n"
    "Requires-Python: >=3.10\nKeywords: k\nAuthor: A\nRequires-Dist: requests\n"
    "Project-URL: Homepage, https://h.example\n"
)


def _sdist_entries(_root: Path) -> dict[str, str]:
    source = core_metadata_source("sdist PKG-INFO", "demo-1.0.tar.gz")
    return _parse_pkg_info(_PKG_INFO, source).provenance


def _installed_entries(_root: Path) -> dict[str, str]:
    message = email.message_from_string(_PKG_INFO)
    source = core_metadata_source("demo.egg-info", "PKG-INFO")
    return _parse_installed_metadata(message, source).provenance


def _wheel_entries(_root: Path) -> dict[str, str]:
    metadata = ProjectMetadata(name="unknown")
    message = email.message_from_string(_PKG_INFO)
    source = core_metadata_source("wheel METADATA", "demo-1.0-py3-none-any.whl")
    _populate_metadata_from_email(metadata, metadata.provenance, message, source)
    return metadata.provenance


_SDIST = "Source: sdist PKG-INFO | File: demo-1.0.tar.gz"
_INSTALLED = "Source: demo.egg-info | File: PKG-INFO"
_WHEEL = "Source: wheel METADATA | File: demo-1.0-py3-none-any.whl"

_READERS: dict[str, tuple[Callable[[Path], dict[str, str]], dict[str, str]]] = {
    "P1-P2-P7-pyproject": (_project_entries, _PROJECT_ENTRIES),
    "P8-poetry": (_poetry_entries, _POETRY_ENTRIES),
    "P9-setup-cfg": (_setuptools_entries({"setup.cfg": _CFG}), _CFG_ENTRIES),
    "P9-joint": (
        _setuptools_entries({"setup.cfg": _CFG, "setup.py": _SETUP_PY}),
        _JOINT_ENTRIES,
    ),
    "P10-sdist": (
        _sdist_entries,
        dict.fromkeys(
            [
                "name",
                "version",
                "description",
                "requires_python",
                "urls",
                "authors",
                "dependencies",
            ],
            _SDIST,
        ),
    ),
    "P13-installed": (
        _installed_entries,
        dict.fromkeys(
            ["name", "version", "description", "requires_python", "keywords", "urls"],
            _INSTALLED,
        ),
    ),
    "P15-wheel": (
        _wheel_entries,
        dict.fromkeys(["name", "version", "dependencies", "authors"], _WHEEL),
    ),
}


@pytest.mark.parametrize("site", sorted(_READERS))
def test_a_reader_writes_todays_entries(site: str, tmp_path: Path) -> None:
    read, expected = _READERS[site]
    assert read(tmp_path) == expected


def test_the_hook_route_and_the_cli_reader_write_the_same_fields(
    tmp_path: Path,
) -> None:
    """Drift guard: for one project the Hatchling hook route writes an entry
    for each field the CLI reader does, with the same ``Field`` text, under
    its own label."""
    cli = _project_entries(tmp_path)
    hatch = hatchling_metadata_core.ProjectMetadata(str(tmp_path), PluginManager())
    hook = metadata_from_hatchling(hatch, tmp_path).provenance
    label = "Source: Hatchling build backend"
    assert hook == {field: label + entry[len(_PY) :] for field, entry in cli.items()}
