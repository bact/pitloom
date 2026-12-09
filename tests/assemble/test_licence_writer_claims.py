# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the claims of the licence writers of the assembler: a
dependency's licence file (pitloom.assemble.spdx3._deps_license_files)
and the element builder's note of a rewritten value
(pitloom.assemble.spdx3._license_elements), each read where the real
writer hands it to the printer.

See also: ``test_deps_license_files.py`` (which files are read, and the
licence they give), ``test_licence_entry_strings.py`` (the entries as
literal strings) and ``tests/extract/test_license_entries.py`` (the
claims of the project's own writers).
"""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from pitloom.assemble.spdx3 import _deps_license_files as files_mod
from pitloom.assemble.spdx3._deps_license_files import (
    dist_file_origin,
    license_from_dist_files,
    with_dist_license_files,
)
from pitloom.assemble.spdx3._license_elements import get_or_create_license_element
from pitloom.core import claim as cm
from pitloom.core.legacy_licence_entry import legacy_change_notes, legacy_licence_entry
from pitloom.core.models import _clear_doc_counters, compute_doc_uuid
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract import _license_change as change_mod
from pitloom.extract import _license_entries as entries_mod
from tests._licenseid_version import UNREADABLE, licenseid_version_as

from .conftest import _FakeDistribution, _FakeMetadata, _FakePackagePath, _make_ci

# A licence text is read from a file and a fake distribution from a directory.
pytestmark = pytest.mark.platform

_TEXTS = Path(__file__).resolve().parent.parent / "fixtures" / "license-texts"
_MIT = (_TEXTS / "attrs-26.1.0-LICENSE").read_text(encoding="utf-8")
_ENTRY = "dep-1.0.dist-info/licenses/LICENSE"
_TOOL = f"licenseid=={version('licenseid')}"
_PRINTED = (
    f"Source: installed metadata | Package: dep | File: {_ENTRY}"
    f" | Method: licenseid_detection | Rule: single-text | Tool: {_TOOL}"
)


@pytest.fixture(name="meta")
def _meta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """The metadata of a fake installed ``dep`` with one MIT licence file."""
    dist = _FakeDistribution(tmp_path, [_FakePackagePath(tmp_path, _ENTRY, _MIT)])
    monkeypatch.setattr(files_mod, "get_pkg_distribution", lambda name: dist)
    return _FakeMetadata({}, license_files=["LICENSE"])


@pytest.mark.usefixtures("licenseid_db_path")
def test_a_dependency_file_is_the_packages_own_claim(meta: Any) -> None:
    with mock.patch.object(
        entries_mod,
        "legacy_licence_entry",
        autospec=True,
        side_effect=legacy_licence_entry,
    ) as printer:
        found = license_from_dist_files("dep", meta, None, "installed metadata")
    assert found == ("MIT", _PRINTED)
    (claim, form), _ = printer.call_args
    assert printer.call_count == 1
    assert (claim.asserter, claim.basis) == (cm.ORIGINATOR, cm.DECLARED)
    assert (claim.method, claim.technique) == (cm.MATCHED, cm.TECHNIQUE_LICENSE_TEXT)
    assert (claim.tool, claim.package, claim.field) == (_TOOL, "dep", cm.LICENSE_FIELD)
    assert claim.source == cm.SourceRef(label=_ENTRY, kind=cm.KIND_PACKAGE_FILE)
    assert (form.source, form.file) == ("installed metadata", _ENTRY)
    assert not cm.claim_problems(claim)


@pytest.mark.usefixtures("licenseid_db_path")
@pytest.mark.parametrize("found", UNREADABLE.values(), ids=list(UNREADABLE))
def test_a_dependency_file_matched_with_no_version_read(
    meta: Any, found: object
) -> None:
    """No ``Tool``, nothing raised: the entry of a match whose tool
    version cannot be read."""
    with licenseid_version_as(found):
        entry = license_from_dist_files("dep", meta, None, "installed metadata")
    assert entry == ("MIT", _PRINTED.removesuffix(f" | Tool: {_TOOL}"))
    assert _PRINTED.endswith(f" | Rule: single-text | Tool: {_TOOL}")


_STATED = "Source: installed metadata | Package: dep"


@pytest.mark.usefixtures("licenseid_db_path")
@pytest.mark.parametrize(
    ("stated", "expected"),
    [
        # Nothing stated, or a placeholder: the file's licence alone.
        (None, ("MIT", _PRINTED, (None, None))),
        ("UNKNOWN", ("MIT", _PRINTED, (None, None))),
        # Other stated text stays; the file's licence is a second one.
        ("Some Licence", ("Some Licence", _STATED, ("MIT", _PRINTED))),
    ],
    ids=["silent", "placeholder", "other-text"],
)
def test_the_entry_of_a_dependency_file(
    meta: Any, stated: str | None, expected: tuple[Any, ...]
) -> None:
    found = with_dist_license_files(
        "dep", meta, (stated, _STATED), "installed metadata"
    )
    assert found == expected


@pytest.mark.usefixtures("licenseid_db_path")
def test_a_stated_body_the_file_agrees_with_is_named_as_written(meta: Any) -> None:
    """The header's text is what was written; LicenseID resolved no value,
    so no resolver key follows it."""
    licence, entry, other = with_dist_license_files(
        "dep", meta, (_MIT, _STATED), "installed metadata"
    )
    assert (licence, other) == ("MIT", (None, None))
    assert entry.startswith(f"{_PRINTED} | Normalized-From: ")
    tail = entry[len(_PRINTED) :]
    assert "Tool" not in tail
    assert "Resolution" not in tail


def test_the_origin_of_a_dependency_file() -> None:
    origin = dist_file_origin("dep", "d/LICENSE", "deployed package")
    assert origin.ref == cm.SourceRef(label="d/LICENSE", kind=cm.KIND_PACKAGE_FILE)
    assert (origin.package, origin.label, origin.file, origin.field) == (
        "dep",
        "deployed package",
        "d/LICENSE",
        None,
    )


@pytest.mark.parametrize(
    ("written", "kinds", "holds", "superseded"),
    [
        ("mit", (cm.CHANGE_FORM,), False, None),
        ("Apache2", (cm.CHANGE_RESPELLED,), True, None),
        ("GPL-2.0+", (cm.CHANGE_EXPANDED,), True, None),
        ("gpl-2.0", (cm.CHANGE_FORM,), False, "GPL-2.0"),
    ],
    ids=["form", "respelled", "expanded", "deprecated"],
)
def test_the_element_builder_prints_the_change_of_the_reading(
    written: str, kinds: tuple[str, ...], holds: bool, superseded: str | None
) -> None:
    """The note of a rewritten value is printed from the change facets of
    the reading that made the value: the kinds, the written value and the
    tool where LicenseID decided, and the deprecated ids apart."""
    doc_uuid = compute_doc_uuid("demo", "1.0", [])
    _clear_doc_counters(doc_uuid)
    with mock.patch.object(
        change_mod,
        "legacy_change_notes",
        autospec=True,
        side_effect=legacy_change_notes,
    ) as printer:
        element = get_or_create_license_element(
            written, "Source: s", _make_ci(), "demo", doc_uuid, Spdx3JsonExporter()
        )
    assert element is not None
    changed = [call.args[0] for call in printer.call_args_list]
    (change,) = [c.change for c in changed if c.change is not None]
    assert change.kinds == kinds
    assert change.written == (written if holds else None)
    assert change.tool == (_TOOL if holds else None)
    named = [c.superseded for c in changed if c.superseded is not None]
    assert [n.split(" ", 1)[0] for n in named] == ([superseded] if superseded else [])
