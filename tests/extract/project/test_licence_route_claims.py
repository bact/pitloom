# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim behind the licence entry of each project route: read where
the real reader hands it to the printer, with the entry it prints.

Every claim is checked against the rules of the claim model
(``claim_problems``), and two fronts that print one entry are compared.

See also: ``test_licence_route_strings.py`` (the entries, one case per
boundary, which also runs on the tree before the claims) and
``tests/extract/test_license_entries.py`` (the helpers).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.field_origin import FieldOrigin, backend_tool
from pitloom.core.legacy_licence_entry import LicenceForm, legacy_licence_entry
from pitloom.core.provenance import provenance_source
from pitloom.extract._core_metadata import (
    archive_metadata_source,
    classifier_provenance,
    core_metadata_entry,
    folder_metadata_source,
)
from pitloom.extract._core_metadata_license import core_metadata_licence_origin
from pitloom.extract._license_entries import stated_claim, stated_licence_entry
from pitloom.extract.project._pyproject_fields import (
    PROJECT_LICENSE_KEY,
    pyproject_licence_entry,
    pyproject_licence_origin,
    pyproject_source,
)
from pitloom.extract.project._setuptools_options import stated_option
from pitloom.extract.project.hatchling import _hatch_claim, _licence_origin
from tests import _licence_route_readers as routes
from tests._licence_route_readers import (
    CLAIM_TOOL,
    CLASSIFIER,
    META,
    MIT,
    POETRY,
    PROJECT,
    TOOL,
    Stated,
)

from ..conftest import Printed

# Every case reads files, archives or a directory written here.
pytestmark = pytest.mark.platform

_STATED = (cm.ORIGINATOR, cm.DECLARED, None, None, None)
_MATCHED = (cm.ORIGINATOR, cm.DECLARED, cm.MATCHED, cm.TECHNIQUE_LICENSE_TEXT)
_SDIST = "demo-1.0.tar.gz"
_WHEEL = "demo-1.0-py3-none-any.whl"


def _facets(claim: cm.Claim) -> tuple[Any, ...]:
    return (claim.asserter, claim.basis, claim.method, claim.technique, claim.tool)


def _source(claim: cm.Claim) -> tuple[Any, ...]:
    """The label, kind, location and container of *claim*'s source."""
    ref = claim.source
    assert ref is not None
    return (ref.label, ref.kind, ref.location, ref.container)


def _claim_of(printed: Printed, entry: str | None) -> cm.Claim:
    """The one claim printed as *entry*, checked against the claim rules."""
    found = [
        claim for claim, form in printed if legacy_licence_entry(claim, form) == entry
    ]
    assert len(found) == 1, [legacy_licence_entry(*pair) for pair in printed]
    (claim,) = found
    assert not cm.claim_problems(claim)
    assert (claim.field, claim.package, claim.value) == (cm.LICENSE_FIELD, None, None)
    return claim


_MANIFEST = ("pyproject.toml", cm.KIND_MANIFEST)
_BACKEND = ("Hatchling build backend", cm.KIND_BUILD_BACKEND)
_Route = Callable[[Path, str], Stated]


def _file_route(directory: Path, lines: str) -> Stated:
    return routes.from_pyproject(directory, PROJECT + lines, {"LICENSE": MIT})


def _hook_route(directory: Path, lines: str) -> Stated:
    return routes.from_hook(directory, PROJECT + lines, {"LICENSE": MIT})


def _sdist_route(directory: Path, lines: str) -> Stated:
    return routes.from_sdist(directory, None, {"LICENSE": MIT}, PROJECT + lines)


@pytest.mark.parametrize(
    ("route", "source", "container"),
    [
        (_file_route, _MANIFEST, None),
        (_hook_route, _BACKEND, None),
        (_sdist_route, _MANIFEST, _SDIST),
    ],
    ids=["file", "hook", "sdist"],
)
@pytest.mark.parametrize(
    ("lines", "location", "matched"),
    [
        ('license = "MIT"\n', "project.license", False),
        (
            'license = "GPL-2.0-only WITH Classpath-exception-2.0"\n',
            "project.license",
            False,
        ),
        ('license = {text = "UNKNOWN"}\n', "project.license.text", False),
        (CLASSIFIER, "project.classifiers", False),
        ('license = {file = "LICENSE"}\n', "project.license.file", True),
    ],
    ids=["id", "with", "placeholder-text", "classifier", "file-table"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_project_table_is_the_claim_of_its_source(
    printed: Printed,
    tmp_path: Path,
    route: _Route,
    source: tuple[str, str],
    container: str | None,
    lines: str,
    location: str,
    matched: bool,
) -> None:
    """The manifest read from a file, from an archive (which the claim
    names as its container) and as a build backend resolved it: the same
    place; a ``file`` table is the manifest's claim, matched."""
    entry = route(tmp_path, lines)[1]
    assert entry is not None
    claim = _claim_of(printed, entry)
    assert _source(claim) == (*source, location, container)
    if matched:
        assert _facets(claim) == (*_MATCHED, CLAIM_TOOL)
        assert entry.endswith(
            f"Field: project.license | Method: licenseid_detection | {TOOL}"
        )
    else:
        # The hook's stated claim names Hatchling, which is not printed.
        tool = backend_tool("hatchling") if route is _hook_route else None
        assert _facets(claim) == (*_STATED[:-1], tool)
        assert entry.endswith(f"Field: {location}")


def test_a_poetry_table_is_the_manifests_claim(
    printed: Printed, tmp_path: Path
) -> None:
    entry = routes.from_pyproject(tmp_path, POETRY + 'license = "MIT"\n', {})[1]
    claim = _claim_of(printed, entry)
    assert _source(claim) == (*_MANIFEST, "tool.poetry.license", None)
    assert _facets(claim) == _STATED


@pytest.mark.parametrize(
    "lines",
    ["", 'license = "  "\n', 'license = ""\n'],
    ids=["absent", "blank", "empty"],
)
def test_no_poetry_licence_is_no_claim(
    printed: Printed, tmp_path: Path, lines: str
) -> None:
    assert routes.from_pyproject(tmp_path, POETRY + lines, {}) == (None,) * 4
    assert not printed


def test_no_project_licence_is_no_claim(printed: Printed, tmp_path: Path) -> None:
    for name, route in (("file", routes.from_pyproject), ("hook", routes.from_hook)):
        (tmp_path / name).mkdir()
        assert route(tmp_path / name, PROJECT, {}) == (None,) * 4
    assert routes.from_sdist(tmp_path, None, {}, PROJECT) == (None,) * 4
    assert not printed


def _sdist_core(directory: Path, pkg_info: bytes) -> Stated:
    return routes.from_sdist(directory, pkg_info, {})


def _wheel_core(directory: Path, metadata: bytes) -> Stated:
    return routes.from_wheel(directory, metadata, {})


@pytest.mark.parametrize(
    ("route", "file", "container"),
    [
        (_sdist_core, "PKG-INFO", _SDIST),
        (_wheel_core, "METADATA", _WHEEL),
        (routes.from_installed, "PKG-INFO", "demo.egg-info"),
    ],
    ids=["sdist", "wheel", "folder"],
)
@pytest.mark.parametrize(
    ("headers", "location", "tail"),
    [
        (b"License-Expression: MIT OR Apache-2.0\n", "License-Expression", ""),
        (b"License-Expression: UNKNOWN\nLicense: GPL-2.0\n", "License", ""),
        (
            b"License: UNKNOWN\nClassifier: License :: OSI Approved :: MIT License\n",
            "Classifier",
            " | Field: Classifier",
        ),
    ],
    ids=["expression", "license", "classifier"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_core_metadata_header_is_the_claim_of_its_file(
    printed: Printed,
    tmp_path: Path,
    route: Callable[[Path, bytes], Stated],
    file: str,
    container: str,
    headers: bytes,
    location: str,
    tail: str,
) -> None:
    """The claim names the file, what holds it and the header picked; the
    entry names them today's way, the header only for a classifier."""
    entry = route(tmp_path, META + headers)[1]
    assert entry is not None
    assert entry.endswith(tail)
    assert ("Field:" in entry) == bool(tail)
    claim = _claim_of(printed, entry)
    assert _source(claim) == (file, cm.KIND_CORE_METADATA, location, container)
    assert _facets(claim) == _STATED


def test_a_blank_header_is_a_claim_with_no_place(
    printed: Printed, tmp_path: Path
) -> None:
    """Declared with no value: the file's claim, at no header."""
    entry = routes.from_installed(tmp_path, META + b"License:\n")[1]
    claim = _claim_of(printed, entry)
    assert _source(claim) == ("PKG-INFO", cm.KIND_CORE_METADATA, None, "demo.egg-info")


def test_the_manifest_writers_name_one_source() -> None:
    """The licence writer and the writer of every other field name one
    source for one key of the manifest, in a file and in an archive;
    today's licence entry names the manifest alone."""
    for key in (PROJECT_LICENSE_KEY, "tool.poetry.license"):
        for container in (None, _SDIST):
            origin = pyproject_licence_origin(key, container)
            assert origin.ref == pyproject_source(key, container)
            assert pyproject_licence_entry(key, container) == (
                f"Source: pyproject.toml | Field: {key}"
            )
    origin = pyproject_licence_origin("project.license.file", _SDIST, label="LICENSE")
    assert stated_licence_entry(origin) == (
        "Source: LICENSE | Field: project.license.file"
    )
    assert origin.ref.container == _SDIST


def test_the_hook_writers_name_one_source() -> None:
    """The hook's licence writer and its writer of every other field make
    one claim for one key: the source, and Hatchling in ``Tool``, which
    today's licence entry does not write."""
    for key in ("license", "license.text", "classifiers"):
        origin = _licence_origin(key)
        hatch = _hatch_claim("license", f"project.{key}")
        assert stated_claim(origin) == hatch
        assert hatch.tool is not None and hatch.tool.startswith("hatchling ")
        assert stated_licence_entry(origin) == (
            f"Source: Hatchling build backend | Field: project.{key}"
        )
    at_file = _licence_origin("license.file", field=PROJECT_LICENSE_KEY)
    assert stated_claim(at_file) == _hatch_claim("license", "project.license.file")
    assert stated_licence_entry(at_file) == (
        "Source: Hatchling build backend | Field: project.license"
    )


@pytest.mark.parametrize(
    "source",
    [
        archive_metadata_source("PKG-INFO", _SDIST, "sdist PKG-INFO"),
        archive_metadata_source("METADATA", _WHEEL, "wheel METADATA"),
        folder_metadata_source("PKG-INFO", "demo.egg-info"),
    ],
    ids=["sdist", "wheel", "folder"],
)
def test_the_fronts_of_one_core_metadata_entry_agree(source: Any) -> None:
    """The licence writer (the legacy source, ``File``: the container) and
    the string front of a classifier (``classifier_provenance``, which the
    PyPI route still calls); the dependencies writer's entry is a claim of
    the file at ``Requires-Dist`` (PR #721)."""
    origin = core_metadata_licence_origin(source)
    entry = stated_licence_entry(origin)
    assert entry == provenance_source(source.legacy_label, file=source.legacy_container)
    dependencies = core_metadata_entry("dependencies", source)
    assert dependencies.startswith(f"Source: {source.file} | Kind: core-metadata")
    assert " | Location: Requires-Dist | " in dependencies
    at_classifier = origin._replace(field="Classifier")
    assert stated_licence_entry(at_classifier) == classifier_provenance(entry)


@pytest.mark.parametrize(
    ("origin", "key", "facets"),
    [
        (FieldOrigin("setup.cfg", "metadata.license"), "license", _STATED),
        (FieldOrigin("setup.cfg", "metadata.classifiers"), "classifiers", _STATED),
        (
            FieldOrigin("setup.py", "license"),
            "license",
            (cm.ORIGINATOR, cm.DECLARED, cm.PARSED, cm.TECHNIQUE_CALL_KEYWORD, None),
        ),
    ],
    ids=["cfg-license", "cfg-classifiers", "py-license"],
)
def test_the_setuptools_option_and_the_licence_printer_agree(
    origin: FieldOrigin, key: str, facets: tuple[Any, ...]
) -> None:
    """A setuptools licence is printed by the writer of every setuptools
    option, from a claim: the licence printer gives the same entry for
    it."""
    option = stated_option("MIT", origin, key)
    assert option.claim is not None
    assert option.claim.field == cm.LICENSE_FIELD
    assert _facets(option.claim) == facets
    assert not cm.claim_problems(option.claim)
    assert option.source == f"Source: {origin.file} | Field: {origin.field}"
    assert legacy_licence_entry(option.claim, LicenceForm()) == option.source
