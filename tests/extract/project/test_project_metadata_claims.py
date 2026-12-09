# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The project-metadata writers write their claims in the claim form
(wiring step 4, PR 4.2): each reader, run on a small project (the real
call shape), writes the literal entries below; the licence and
dependencies entries keep today's strings. A drift guard holds the CLI
reader and the Hatchling hook route to the same locations.

See also: tests/assemble/test_main_package_provenance.py (what the SBOM
writes of them), tests/core/test_field_origin_claim_form.py (the helpers).
"""

from __future__ import annotations

import email
import email.message
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path

import hatchling.metadata.core as hatchling_metadata_core
import pytest
from hatchling.plugin.manager import PluginManager

from pitloom.core import claim as cm
from pitloom.core.claim import entry as ce
from pitloom.core.project import ProjectMetadata
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.extract._core_metadata import (
    archive_metadata_source,
    folder_metadata_source,
)
from pitloom.extract.project._setup_cfg_directives import (
    directive_source,
    version_file_claim,
)
from pitloom.extract.project.hatchling import metadata_from_hatchling
from pitloom.extract.project.installed import _parse_installed_metadata
from pitloom.extract.project.pyproject import read_pyproject
from pitloom.extract.project.sdist import _parse_pkg_info
from pitloom.extract.project.setuptools import read_setuptools
from pitloom.extract.wheel import _populate_metadata_from_email

pytestmark = pytest.mark.platform

_TAIL = " | Asserter: originator | Basis: declared"
_KEYWORD = " | Asserter: originator | Method: parsed | Technique: call-keyword"


def _read(label: str, location: str, container: str = "") -> str:
    """A plain claim string of the manifest or Core Metadata *label*."""
    kind = "manifest" if label in ("pyproject.toml", "setup.cfg") else "core-metadata"
    inside = f" | Container: {container}" if container else ""
    return f"Source: {label} | Kind: {kind} | Location: {location}{inside}{_TAIL}"


def _py(key: str) -> str:
    return _read("pyproject.toml", key)


def _setup_py(keyword: str) -> str:
    return (
        f"Source: setup.py | Kind: manifest | Location: {keyword}{_KEYWORD}"
        " | Basis: declared"
    )


@pytest.mark.parametrize(
    ("method", "location", "expected"),
    [
        (
            "attr_directive",
            "__version__",
            "Source: pkg/__init__.py | Kind: package-file | Location: __version__"
            " | Asserter: originator | Method: parsed | Technique: module-attribute"
            " | Basis: declared",
        ),
        (
            "file_directive",
            None,
            "Source: VERSION | Kind: package-file | Asserter: originator"
            " | Technique: file-directive | Basis: declared",
        ),
    ],
    ids=["attr", "file"],
)
def test_a_version_file_entry(method: str, location: str | None, expected: str) -> None:
    name = "pkg/__init__.py" if location else "./VERSION"
    entry = directive_source(name, method, location)
    assert entry == expected
    assert isinstance(entry, ce.ClaimEntry)
    assert not cm.claim_problems(version_file_claim(name, method, location))
    assert UNKNOWN_VERSION == "unknown"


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
urls = {"Home page" = "https://h.example"}

[project.optional-dependencies]
x = ["rich"]
"""

_PROJECT_ENTRIES = {
    "name": _py("project.name"),
    "version": _py("project.version"),
    "description": _py("project.description"),
    "urls": _py('project.urls."Home page"'),
    "dependencies": (
        "Source: pyproject.toml | "
        "Field: project.dependencies, project.optional-dependencies"
    ),
    "authors": _py("project.authors"),
    "keywords": _py("project.keywords"),
    "readme": _py("project.readme"),
    "requires_python": _py("project.requires-python"),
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
repository = ""
documentation = "https://d.example"

[tool.poetry.dependencies]
python = ">=3.10"
requests = "*"
"""

_POETRY_ENTRIES = {
    "name": _py("tool.poetry.name"),
    "version": _py("tool.poetry.version"),
    "description": _py("tool.poetry.description"),
    "readme": _py("tool.poetry.readme"),
    "authors": _py("tool.poetry.authors"),
    "urls": _py("tool.poetry.homepage") + "\n" + _py("tool.poetry.documentation"),
    "dependencies": "Source: pyproject.toml | Field: tool.poetry.dependencies",
    "requires_python": _py("tool.poetry.dependencies.python"),
    "keywords": _py("tool.poetry.keywords"),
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
    "name": _read("setup.cfg", "metadata.name"),
    "version": _read("setup.cfg", "metadata.version"),
    "description": _read("setup.cfg", "metadata.description"),
    "requires_python": "Source: setup.cfg | Field: options.python_requires",
    "keywords": "Source: setup.cfg | Field: metadata.keywords",
    "dependencies": "Source: setup.cfg | Field: options.install_requires",
    "authors": _read("setup.cfg", "metadata.author_email"),
    "urls": _read("setup.cfg", "metadata.url"),
}

# Each keyword joins a setup.cfg option of the same field: two-file entries.
_SETUP_PY = (
    "from setuptools import setup\n"
    'setup(name="demo", author="B", project_urls={"D x": "u"})\n'
)

_JOINT_ENTRIES = {
    **_CFG_ENTRIES,
    "name": _setup_py("name"),
    "authors": _setup_py("author") + "\n" + _read("setup.cfg", "metadata.author_email"),
    "urls": _read("setup.cfg", "metadata.url") + "\n" + _setup_py('project_urls."D x"'),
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
_SDIST_NAME = "demo-1.0.tar.gz"
_WHEEL_NAME = "demo-1.0-py3-none-any.whl"


def _sdist_entries(_root: Path) -> dict[str, str]:
    source = archive_metadata_source("PKG-INFO", _SDIST_NAME, "sdist PKG-INFO")
    return _parse_pkg_info(_PKG_INFO, source).provenance


def _installed_entries(_root: Path) -> dict[str, str]:
    message = email.message_from_string(_PKG_INFO)
    source = folder_metadata_source("PKG-INFO", "demo.egg-info")
    return _parse_installed_metadata(message, source).provenance


def _wheel_entries(_root: Path) -> dict[str, str]:
    metadata = ProjectMetadata(name="unknown")
    message = email.message_from_string(_PKG_INFO)
    source = archive_metadata_source("METADATA", _WHEEL_NAME, "wheel METADATA")
    _populate_metadata_from_email(metadata, metadata.provenance, message, source)
    return metadata.provenance


_HEADERS = {
    "name": "Name",
    "version": "Version",
    "description": "Summary",
    "requires_python": "Requires-Python",
    "keywords": "Keywords",
    "urls": "Project-URL",
    "authors": "Author",
}


def _core(file: str, container: str, fields: list[str]) -> dict[str, str]:
    return {f: _read(file, _HEADERS[f], container) for f in fields}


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
        {
            **_core(
                "PKG-INFO",
                _SDIST_NAME,
                [
                    "name",
                    "version",
                    "description",
                    "requires_python",
                    "urls",
                    "authors",
                ],
            ),
            "dependencies": "Source: sdist PKG-INFO | File: demo-1.0.tar.gz",
        },
    ),
    "P13-installed": (
        _installed_entries,
        _core(
            "PKG-INFO",
            "demo.egg-info",
            ["name", "version", "description", "requires_python", "keywords", "urls"],
        ),
    ),
    "P15-wheel": (
        _wheel_entries,
        {
            **_core("METADATA", _WHEEL_NAME, ["name", "version", "description"]),
            "dependencies": "Source: wheel METADATA | File: " + _WHEEL_NAME,
            **_core("METADATA", _WHEEL_NAME, ["authors", "urls"]),
        },
    ),
}


@pytest.mark.parametrize("site", sorted(_READERS))
def test_a_reader_writes_its_entries(site: str, tmp_path: Path) -> None:
    read, expected = _READERS[site]
    found = read(tmp_path)
    assert {field: str(entry) for field, entry in found.items()} == expected
    assert list(found) == list(expected)


def test_the_hook_route_and_the_cli_reader_write_the_same_fields(
    tmp_path: Path,
) -> None:
    """Drift guard: for one project the Hatchling hook route writes an entry
    for each field the CLI reader does, at the same location, under its own
    label and kind, Hatchling in ``Tool``."""
    cli = _project_entries(tmp_path)
    hatch = hatchling_metadata_core.ProjectMetadata(str(tmp_path), PluginManager())
    hook = metadata_from_hatchling(hatch, tmp_path).provenance
    tool = f" | Tool: hatchling {version('hatchling')}"
    expected = {
        field: entry.replace(
            "Source: pyproject.toml | Kind: manifest",
            "Source: Hatchling build backend | Kind: build-backend",
        ).replace(" | Basis: declared", f"{tool} | Basis: declared")
        for field, entry in cli.items()
    }
    expected["dependencies"] = (
        "Source: Hatchling build backend | "
        "Field: project.dependencies, project.optional-dependencies"
    )
    assert {field: str(entry) for field, entry in hook.items()} == expected


def _authors_entry(route: str, author: str) -> tuple[int, str]:
    """The authors read from a Core Metadata ``Author`` header *author* on
    *route* (an sdist's ``PKG-INFO``, a wheel's ``METADATA``), and their
    entry."""
    text = f"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nAuthor: {author}\n"
    if route == "sdist":
        source = archive_metadata_source("PKG-INFO", "a.tar.gz", "sdist PKG-INFO")
        metadata = _parse_pkg_info(text, source)
    else:
        metadata = ProjectMetadata(name="unknown")
        source = archive_metadata_source("METADATA", _WHEEL_NAME, "wheel METADATA")
        _populate_metadata_from_email(
            metadata, metadata.provenance, email.message_from_string(text), source
        )
    return len(metadata.authors), metadata.provenance["authors"]


@pytest.mark.parametrize("route", ["sdist", "wheel"])
@pytest.mark.parametrize(
    ("author", "count"),
    [
        ("Smith, John", 1),
        ("A B, C D", 1),
        ("A B and C D", 1),
        ("Ann <a@x.org>, Bob <b@x.org>", 2),
    ],
    ids=["comma", "two-names-comma", "two-names-and", "split"],
)
def test_an_author_field_read_as_one_part_is_not_list_split(
    route: str, author: str, count: int
) -> None:
    """``list-split`` only for a field cut into more than one author; a
    name field read as one though it holds a joiner (said by an ``INFO:``
    line) is read."""
    read, entry = _authors_entry(route, author)
    assert read == count
    assert ("Technique: list-split" in entry) is (count > 1)
