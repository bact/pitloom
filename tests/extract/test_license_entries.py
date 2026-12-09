# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.extract._license_entries: the claim each licence
writer makes, read where the real writer hands it to the printer, and the
entry it prints.

See also: ``tests/core/test_legacy_licence_entry.py`` (the printer),
``test_license_change.py`` (the keys of a rewritten value) and
``tests/assemble/test_licence_writer_claims.py`` (a dependency's files).
"""

from __future__ import annotations

import tempfile
from collections.abc import Iterator
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

import pytest
from pyproject_metadata import License

from pitloom.core import claim as cm
from pitloom.core.legacy_entry import NO_FIELD, legacy_claim_entry
from pitloom.core.legacy_licence_entry import LicenceForm, legacy_licence_entry
from pitloom.core.project import ProjectMetadata
from pitloom.extract import _license_entries as entries_mod
from pitloom.extract import copyright_notices
from pitloom.extract._license import (
    apply_in_package_license_files,
    license_from_candidates,
    stated_license,
    stated_license_entry,
)
from pitloom.extract._license_detect import license_candidates_from_members
from pitloom.extract._license_entries import (
    LicenceOrigin,
    file_origin,
    matched_claim,
    stated_claim,
    stated_licence_entry,
)
from pitloom.extract.project._pyproject_license import (
    _resolve_license_hint,
    stated_pyproject_license,
)
from pitloom.extract.project.hatchling import _licence_provenance
from tests._licenseid_version import UNREADABLE, licenseid_version_as

# Licence texts are read from files, and a licence file from a directory.
pytestmark = pytest.mark.platform

_TEXTS = Path(__file__).resolve().parent.parent / "fixtures" / "license-texts"
_MIT = (_TEXTS / "attrs-26.1.0-LICENSE").read_text(encoding="utf-8")
_INSTALLED = version("licenseid")
_TOOL = f"licenseid=={_INSTALLED}"
_DETECTED = f"Method: licenseid_detection | Rule: single-text | Tool: {_TOOL}"
_CFF = b"cff-version: 1.2.0\nlicense: Apache-2.0\n"

Printed = list[tuple[cm.Claim, LicenceForm]]


@pytest.fixture(name="printed")
def _printed() -> Iterator[Printed]:
    """Each claim and form a licence writer hands to the printer."""
    seen: Printed = []

    def spy(claim: cm.Claim, form: LicenceForm) -> str:
        seen.append((claim, form))
        return legacy_licence_entry(claim, form)

    with mock.patch.object(
        entries_mod, "legacy_licence_entry", autospec=True, side_effect=spy
    ):
        yield seen


def _facets(claim: cm.Claim) -> tuple[Any, ...]:
    return (claim.asserter, claim.basis, claim.method, claim.technique, claim.tool)


_STATED = (cm.ORIGINATOR, cm.DECLARED, None, None, None)
_MATCHED = (
    cm.ORIGINATOR,
    cm.DECLARED,
    cm.MATCHED,
    cm.TECHNIQUE_LICENSE_TEXT,
    _TOOL,
)


@pytest.mark.parametrize(
    ("members", "archive", "licence", "entry", "facets", "ref"),
    [
        (
            {"CITATION.cff": _CFF},
            None,
            "Apache-2.0",
            "Source: CITATION.cff | Field: license | Rule: stated-in-file",
            _STATED,
            ("CITATION.cff", "license", None),
        ),
        (
            {"LICENSE": _MIT.encode()},
            None,
            "MIT",
            f"Source: LICENSE | {_DETECTED}",
            _MATCHED,
            ("LICENSE", None, None),
        ),
        (
            {"LICENSE": _MIT.encode()},
            "p-1.0.tar.gz",
            "MIT",
            f"Source: LICENSE | File: p-1.0.tar.gz | {_DETECTED}",
            _MATCHED,
            ("LICENSE", None, "p-1.0.tar.gz"),
        ),
    ],
    ids=["stated-in-file", "text", "text-in-archive"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_project_file_is_the_originators_claim(
    printed: Printed,
    members: dict[str, bytes],
    archive: str | None,
    licence: str,
    entry: str,
    facets: tuple[Any, ...],
    ref: tuple[str, str | None, str | None],
) -> None:
    found = license_from_candidates(license_candidates_from_members(members, archive))
    assert found == (licence, entry)
    ((claim, _form),) = printed
    assert _facets(claim) == facets
    assert claim.field == cm.LICENSE_FIELD
    assert claim.package is None
    assert claim.value is None
    source = claim.source
    assert source is not None
    assert (source.label, source.location, source.container) == ref
    assert source.kind == cm.KIND_PACKAGE_FILE
    assert not cm.claim_problems(claim)


def test_the_project_readers_record_the_printed_claim(printed: Printed) -> None:
    """The one call every project reader makes writes the entry of the
    claim, in the slot the manifest's silence gives it."""
    metadata = ProjectMetadata(name="p")
    apply_in_package_license_files(metadata, {"LICENSE": _MIT.encode()}, "p.tar.gz")
    assert metadata.license_name == "MIT"
    assert metadata.provenance["license"] == (
        f"Source: LICENSE | File: p.tar.gz | {_DETECTED}"
    )
    ((claim, form),) = printed
    assert _facets(claim) == _MATCHED
    assert form.rule == "single-text"


def _table(tmp_path: Path, text: str) -> tuple[Any, Path]:
    (tmp_path / "LICENCE.md").write_text(text, encoding="utf-8")
    return License(text="", file=tmp_path / "LICENCE.md"), tmp_path


@pytest.mark.parametrize(
    ("case", "licence", "entry", "facets", "location"),
    [
        # An id with spaces around it: the value read, at its key.
        (
            " MIT ",
            "MIT",
            "Source: pyproject.toml | Field: project.license",
            _STATED,
            "project.license",
        ),
        (
            License(text="My own terms", file=None),
            "My own terms",
            "Source: pyproject.toml | Field: project.license.text",
            _STATED,
            "project.license.text",
        ),
        (
            License(text=_MIT, file=None),
            "MIT",
            "Source: pyproject.toml | Field: project.license.text"
            f" | Method: licenseid_detection | Tool: {_TOOL}",
            _MATCHED,
            "project.license.text",
        ),
        # A file table read by the back-end: the key the entry names is
        # the table, the claim's place the file key.
        (
            License(text=_MIT, file=Path("LICENCE.md")),
            "MIT",
            "Source: pyproject.toml | Field: project.license"
            f" | Method: licenseid_detection | Tool: {_TOOL}",
            _MATCHED,
            "project.license.file",
        ),
        # A file table read here: the entry names the file alone.
        (
            "file-table",
            "MIT",
            f"Source: LICENCE.md | Method: licenseid_detection | Tool: {_TOOL}",
            _MATCHED,
            "project.license.file",
        ),
    ],
    ids=["id", "text", "text-matched", "file-as-text", "file-read"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_manifest_licence_is_the_manifests_claim(
    printed: Printed,
    tmp_path: Path,
    case: Any,
    licence: str,
    entry: str,
    facets: tuple[Any, ...],
    location: str,
) -> None:
    obj, where = _table(tmp_path, _MIT) if case == "file-table" else (case, None)
    assert stated_pyproject_license(obj, [], where) == (licence, entry)
    ((claim, _form),) = printed
    assert _facets(claim) == facets
    source = claim.source
    assert source is not None
    assert (source.label, source.kind) == ("pyproject.toml", cm.KIND_MANIFEST)
    assert source.location == location
    assert source.container is None
    assert not cm.claim_problems(claim)


def test_a_classifier_is_the_manifests_claim(printed: Printed) -> None:
    names = ["License :: OSI Approved :: MIT License"]
    found = stated_pyproject_license(None, names, None)
    assert found == (
        "MIT License",
        "Source: pyproject.toml | Field: project.classifiers",
    )
    ((claim, _form),) = printed
    assert _facets(claim) == _STATED
    assert claim.source is not None
    assert claim.source.location == "project.classifiers"


def test_an_id_as_written_is_no_entry_and_no_claim(printed: Printed) -> None:
    """The default entry of the field is the caller's: nothing printed."""
    assert stated_pyproject_license("MIT", [], None) == ("MIT", None)
    assert not printed


def test_an_empty_table_is_no_entry_and_no_claim(printed: Printed) -> None:
    """The licence an empty table gives is not held here: it is a known
    bug (``working-docs/design/known-bugs/licences-and-licenseid.md``)."""
    found = stated_pyproject_license(License(text="", file=None), [], None)
    assert found[1] is None
    assert not printed


def _hook_origin(key: str) -> LicenceOrigin:
    """The claim route's origin for the text the hook writes of
    ``project.<key>``. The kind is the manifest's: the hook's own claim
    comes with its step, and the kind is not printed."""
    return LicenceOrigin(
        cm.SourceRef(
            label="Hatchling build backend",
            kind=cm.KIND_MANIFEST,
            location=f"project.{key}",
        )
    )


@pytest.mark.parametrize("key", ["license", "license.text"])
@pytest.mark.parametrize(
    ("hint", "found", "licence", "tail"),
    [
        (_MIT, _INSTALLED, "MIT", f" | Method: licenseid_detection | Tool: {_TOOL}"),
        (_MIT, UNREADABLE["not-installed"], "MIT", " | Method: licenseid_detection"),
        (_MIT, UNREADABLE["none"], "MIT", " | Method: licenseid_detection"),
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
def test_the_string_front_prints_the_same_entry(
    key: str, hint: str, found: object, licence: str | None, tail: str | None
) -> None:
    """The Hatchling hook holds its source as a string, the field string
    its reader makes: the same licence and text as the claim's entry, with
    a version read or not; one writer drifting from the other shows here."""
    field = _licence_provenance(key)
    assert field == f"Source: Hatchling build backend | Field: project.{key}"
    expected = (licence, None if tail is None else field + tail)
    with licenseid_version_as(found):
        assert stated_license(hint, field) == expected
        assert stated_license_entry(hint, _hook_origin(key)) == expected


@pytest.mark.parametrize(
    ("found", "entry"),
    [
        (_INSTALLED, f"Method: licenseid_detection | Tool: {_TOOL}"),
        (UNREADABLE["not-installed"], "Method: licenseid_detection"),
    ],
    ids=["version", "no-version"],
)
def test_the_string_front_with_no_source(found: object, entry: str) -> None:
    """Only the string front has no source: a claim always names one."""
    with licenseid_version_as(found):
        assert stated_license(_MIT) == ("MIT", entry)
        assert stated_license("  ") == (None, None)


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
    assert _facets(stated_claim(origin)) == _STATED
    assert _facets(matched_claim(origin)) == _MATCHED
    dependency = origin._replace(package="dep", label="s", file="f", field=NO_FIELD)
    assert stated_claim(dependency).package == "dep"
    assert stated_licence_entry(dependency) == "Source: s | Package: dep | File: f"
    assert stated_licence_entry(origin) == (
        "Source: codemeta.json | File: a.whl | Field: license"
    )


def test_copyright_notices_are_the_originators_parsed_claim() -> None:
    members = {
        "LICENSE": b"Copyright 2026 A Person\n",
        "COPYING": b"Copyright 2025 B Org\n",
    }
    metadata = ProjectMetadata(name="p")
    with mock.patch.object(
        copyright_notices,
        "legacy_claim_entry",
        autospec=True,
        side_effect=legacy_claim_entry,
    ) as printer:
        copyright_notices.apply_in_package_copyright(metadata, members, "p.tar.gz")
    assert metadata.provenance["copyright_text"] == (
        "Source: LICENSE, COPYING | File: p.tar.gz | Method: copyright_notice_lines"
    )
    (claim, form), _ = printer.call_args
    assert form.method == "copyright_notice_lines"
    assert (claim.asserter, claim.basis) == (cm.ORIGINATOR, cm.DECLARED)
    assert (claim.method, claim.technique) == (cm.PARSED, "copyright-lines")
    assert claim.field == "copyright_text"
    assert claim.source == cm.SourceRef(
        label="LICENSE, COPYING", kind=cm.KIND_PACKAGE_FILE, container="p.tar.gz"
    )
    assert not cm.claim_problems(claim)


def test_resolve_license_hint_file_object_reads_content() -> None:
    """A License object exposing ``.file`` reads the referenced file's
    content as the detection hint."""
    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        (tmp_path / "LICENSE.txt").write_text("MIT License text", encoding="utf-8")
        license_obj = SimpleNamespace(file="LICENSE.txt")
        hint, origin, fallback = _resolve_license_hint(license_obj, tmp_path)
    assert hint == "MIT License text"
    assert stated_licence_entry(origin) == "Source: LICENSE.txt"
    assert fallback is None
