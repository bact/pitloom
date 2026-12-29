# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.extract._license_entries: the claim each licence
writer makes, read from the entry the real writer records.

See also: ``test_license_change.py`` (the facets of a rewritten value) and
``tests/assemble/test_licence_writer_claims.py`` (a dependency's files).
"""

from __future__ import annotations

import tempfile
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pyproject_metadata import License

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ReadEntry
from pitloom.core.project import ProjectMetadata
from pitloom.extract._license import (
    apply_in_package_license_files,
    stated_license_entry,
    stating_file,
)
from pitloom.extract._license_entries import (
    LicenceOrigin,
    file_origin,
    matched_claim,
    matched_licence_entry,
    stated_claim,
    stated_licence_entry,
)
from pitloom.extract._license_root_read import metadata_read
from pitloom.extract.project import read_project
from pitloom.extract.project._pyproject_license import (
    _resolve_license_hint,
    stated_pyproject_license,
)
from pitloom.extract.project.hatchling import _licence_origin
from tests._licenseid_version import UNREADABLE, licenseid_version_as

# Licence texts are read from files, and a licence file from a directory.
pytestmark = pytest.mark.platform

_TEXTS = Path(__file__).resolve().parent.parent / "fixtures" / "license-texts"
_MIT = (_TEXTS / "attrs-26.1.0-LICENSE").read_text(encoding="utf-8")
_INSTALLED = version("licenseid")
_TOOL = f"licenseid {_INSTALLED}"
_CFF = b"cff-version: 1.2.0\nlicense: Apache-2.0\n"


def _facets(claim: cm.Claim) -> tuple[Any, ...]:
    return (claim.asserter, claim.basis, claim.method, claim.technique, claim.tool)


def _claim_of(entry: str | None) -> cm.Claim:
    """The one claim *entry* keeps, checked against the claim rules; the
    entry is its string."""
    assert isinstance(entry, ReadEntry)
    (claim,) = entry.claims
    assert claim is entry.claim
    assert entry == cm.claim_text(claim)
    assert not cm.claim_problems(claim)
    return claim


_STATED = (cm.ORIGINATOR, cm.DECLARED, None, None, None)
_MATCHED = (
    cm.ORIGINATOR,
    cm.DECLARED,
    cm.MATCHED,
    cm.TECHNIQUE_LICENSE_TEXT,
    _TOOL,
)


@pytest.mark.parametrize(
    ("members", "archive", "licence", "facets", "ref"),
    [
        (
            {"CITATION.cff": _CFF},
            None,
            "Apache-2.0",
            _STATED,
            ("CITATION.cff", "license", None),
        ),
        ({"LICENSE": _MIT.encode()}, None, "MIT", _MATCHED, ("LICENSE", None, None)),
        (
            {"LICENSE": _MIT.encode()},
            "p-1.0.tar.gz",
            "MIT",
            _MATCHED,
            ("LICENSE", None, "p-1.0.tar.gz"),
        ),
    ],
    ids=["stated-in-file", "text", "text-in-archive"],
)
def test_a_project_file_is_the_originators_claim(
    members: dict[str, bytes],
    archive: str | None,
    licence: str,
    facets: tuple[Any, ...],
    ref: tuple[str, str | None, str | None],
) -> None:
    """In the slot the manifest's silence gives it."""
    metadata = ProjectMetadata(name="p")
    apply_in_package_license_files(metadata, members, archive, project="p")
    assert metadata.license_name == licence
    claim = _claim_of(metadata.provenance["license"])
    assert _facets(claim) == facets
    assert claim.field == cm.LICENSE_FIELD
    assert claim.package is None
    assert claim.value is None
    source = claim.source
    assert source is not None
    assert (source.label, source.location, source.container) == ref
    assert source.kind == cm.KIND_PACKAGE_FILE


def _table(tmp_path: Path, text: str) -> tuple[Any, Path]:
    (tmp_path / "LICENCE.md").write_text(text, encoding="utf-8")
    return License(text="", file=tmp_path / "LICENCE.md"), tmp_path


@pytest.mark.parametrize(
    ("case", "licence", "facets", "location"),
    [
        # An id with spaces around it: the value read, at its key.
        (" MIT ", "MIT", _STATED, "project.license"),
        (
            License(text="My own terms", file=None),
            "My own terms",
            _STATED,
            "project.license.text",
        ),
        (License(text=_MIT, file=None), "MIT", _MATCHED, "project.license.text"),
        # A file table read by the back-end, and one read here.
        (
            License(text=_MIT, file=Path("LICENCE.md")),
            "MIT",
            _MATCHED,
            "project.license.file",
        ),
        ("file-table", "MIT", _MATCHED, "project.license.file"),
    ],
    ids=["id", "text", "text-matched", "file-as-text", "file-read"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_manifest_licence_is_the_manifests_claim(
    tmp_path: Path,
    case: Any,
    licence: str,
    facets: tuple[Any, ...],
    location: str,
) -> None:
    obj, where = _table(tmp_path, _MIT) if case == "file-table" else (case, None)
    value, entry = stated_pyproject_license(obj, [], where)
    assert value == licence
    claim = _claim_of(entry)
    assert _facets(claim) == facets
    source = claim.source
    assert source is not None
    assert (source.label, source.kind) == ("pyproject.toml", cm.KIND_MANIFEST)
    assert source.location == location
    assert source.container is None


def test_a_classifier_is_the_manifests_claim() -> None:
    names = ["License :: OSI Approved :: MIT License"]
    value, entry = stated_pyproject_license(None, names, None)
    assert value == "MIT License"
    claim = _claim_of(entry)
    assert _facets(claim) == _STATED
    assert claim.source is not None
    assert claim.source.location == "project.classifiers"


def test_an_id_as_written_is_no_entry() -> None:
    """The default entry of the field is the caller's."""
    assert stated_pyproject_license("MIT", [], None) == ("MIT", None)


def test_an_empty_table_is_no_entry() -> None:
    """The licence an empty table gives is not held here: it is a known
    bug (``working-docs/design/known-bugs/licences-and-licenseid.md``)."""
    assert stated_pyproject_license(License(text="", file=None), [], None)[1] is None


@pytest.mark.parametrize("key", ["license", "license.text"])
@pytest.mark.parametrize(
    ("hint", "found", "licence", "tool"),
    [
        (_MIT, _INSTALLED, "MIT", _TOOL),
        (_MIT, UNREADABLE["not-installed"], "MIT", "licenseid"),
        (_MIT, UNREADABLE["none"], "MIT", "licenseid"),
        ("  ", _INSTALLED, None, None),
        ("  ", UNREADABLE["not-installed"], None, None),
        (" MIT ", _INSTALLED, "MIT", None),
        ("My own terms", _INSTALLED, "My own terms", None),
    ],
    ids=[
        "matched",
        "matched-not-installed",
        "matched-no-version",
        "blank",
        "blank-not-installed",
        "id",
        "text",
    ],
)
def test_the_hook_front(
    key: str, hint: str, found: object, licence: str | None, tool: str | None
) -> None:
    """The licence of the Hatchling hook, with LicenseID's version read or
    not: an entry only of a text it matched."""
    origin = _licence_origin(key)
    with licenseid_version_as(found):
        value, entry = stated_license_entry(hint, origin)
    assert value == licence
    if tool is None:
        assert entry is None
        return
    claim = _claim_of(entry)
    assert _facets(claim) == (*_MATCHED[:-1], tool)
    assert claim.source == origin.ref
    assert origin.ref.kind == cm.KIND_BUILD_BACKEND


def test_origins_and_claims() -> None:
    origin = file_origin("codemeta.json", "a.whl", field="license")
    assert origin == LicenceOrigin(
        cm.SourceRef(
            label="codemeta.json",
            kind=cm.KIND_PACKAGE_FILE,
            location="license",
            container="a.whl",
        )
    )
    for made, entry, facets in (
        (stated_claim(origin), stated_licence_entry(origin), _STATED),
        (matched_claim(origin), matched_licence_entry(origin), _MATCHED),
    ):
        assert _claim_of(entry) == made
        assert _facets(made) == facets
    assert stated_claim(origin._replace(package="dep")).package == "dep"


def test_resolve_license_hint_file_object_reads_content() -> None:
    """A License object exposing ``.file`` reads the referenced file's
    content as the detection hint."""
    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        (tmp_path / "LICENSE.txt").write_text("MIT License text", encoding="utf-8")
        license_obj = SimpleNamespace(file="LICENSE.txt")
        hint, origin, fallback = _resolve_license_hint(license_obj, tmp_path)
    assert hint == "MIT License text"
    assert origin.ref == cm.SourceRef(
        label="pyproject.toml",
        kind=cm.KIND_MANIFEST,
        location="project.license.file",
    )
    assert fallback is None


def test_a_licence_text_in_setup_py_is_matched(tmp_path: Path) -> None:
    """The whole text as the option's value: how it was read, not only where."""
    setup = f"from setuptools import setup\nsetup(name='p', license={_MIT!r})\n"
    (tmp_path / "setup.py").write_text(setup, encoding="utf-8")
    read = metadata_read(read_project(tmp_path, quiet=True)[0])
    assert read is not None and read.licence.value == "MIT"
    assert _facets(_claim_of(read.licence.entry)) == _MATCHED


@pytest.mark.parametrize(
    ("container", "shown"),
    [
        ("p.egg-info", "p.egg-info/PKG-INFO"),
        ("p-1.dist-info", "p-1.dist-info/PKG-INFO"),
        ("p-1.tar.gz", "PKG-INFO"),
    ],
)
def test_the_file_stating_a_licence(container: str, shown: str) -> None:
    source = cm.SourceRef(
        label="PKG-INFO", kind=cm.KIND_CORE_METADATA, container=container
    )
    claim = cm.Claim(field=cm.LICENSE_FIELD, source=source)
    assert stating_file(ReadEntry.of((claim,))) == shown


def test_a_licence_of_no_named_file_is_of_the_metadata() -> None:
    assert stating_file(None) == "the project metadata"
