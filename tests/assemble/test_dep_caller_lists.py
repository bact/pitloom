# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the entry of a declared or locked list a library caller gave
with no provenance
(:func:`pitloom.assemble.spdx3.deps_installed.caller_list_entry`).

See also: test_dep_claims.py (the entries of a package),
test_dep_version_record.py (the record of a version).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.deps import add_dependencies
from pitloom.core import claim as cm
from pitloom.core import invocation
from pitloom.core.document import DocumentModel
from pitloom.core.field_origin import FieldOrigin, origin_source, stated_claim_entry
from pitloom.core.lock_origin import LockOrigin, lock_provenance
from pitloom.core.project import ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._assembling import build
from tests._author_routes import CREATED

from .conftest import _make_ci

pytestmark = pytest.mark.platform  # the label is a path

_LISTED = stated_claim_entry(
    "dependencies", origin_source(FieldOrigin("pyproject.toml", "project.dependencies"))
)
_UV_LOCK = lock_provenance(LockOrigin("uv.lock", "resolved_lockfile"))


def _statements(locked: list[str], **provenance: str) -> dict[tuple[str, str], Any]:
    """Each provenance statement of the packages of a caller's project, by
    package and kind."""
    project = ProjectMetadata(
        name="main",
        dependencies=["idna>=4", "six==1.15.0"],
        locked_dependencies=locked,
        provenance=dict(provenance),
    )
    doc = DocumentModel(project=project, creation_metadata=CREATED)
    graph = json.loads(build(doc, offline=True).to_json())["@graph"]
    names = {element.get("spdxId"): element.get("name") for element in graph}
    stated = [
        (names[element["subject"]], json.loads(element["statement"]))
        for element in graph
        if "provenance/" in element.get("statement", "")
    ]
    return {(name, found["kind"]): found for name, found in stated}


def test_a_callers_lock_with_no_provenance_names_the_caller() -> None:
    """The caller hands on the project's lock, so ``originator``; the version
    of a package only it lists is the lock's, not parsed from a pin."""
    found = _statements(["idna==3.6", "six==1.16.0", "zope==5"], dependencies=_LISTED)
    caller = {"asserter": cm.ORIGINATOR, "basis": cm.DECLARED, "kind": cm.KIND_CALLER}

    def _of_caller(claim: dict[str, Any], **more: str) -> None:
        assert Path(claim.pop("source")).name == Path(__file__).name
        assert claim == {**caller, **more}

    zope = found["zope", "fields"]
    assert "legacy" not in zope
    assert sorted(zope["field"]) == ["dependency", "version"]
    for claim in zope["field"].values():
        _of_caller(claim, package="zope")
    idna = found["idna", "fields"]["field"]["version"]
    _of_caller(idna, package="idna", rule=cm.RULE_EXPLICIT_PIN)
    for name, over in (("idna", "pyproject.toml"), ("six", Path(__file__).name)):
        record = found[name, "conflict"]
        assert record["schema"].endswith("conflict/2")
        assert Path(record["candidate"][1]["source"]).name == over


@pytest.mark.parametrize(
    ("locked", "rule"), [("4.1", None), ("3.6", cm.RULE_EXPLICIT_PIN)]
)
@pytest.mark.parametrize("words", ["my lock tool", "Source: my.lock"])
def test_a_version_of_a_lock_a_caller_describes_names_the_caller(
    words: str, locked: str, rule: str | None
) -> None:
    """No reader wrote the words, so the version is the caller's, without
    them; a package only the lock lists has them as its ``dependency`` entry
    and no version claim. The conflict record keeps both sides."""
    found = _statements(
        [f"idna=={locked}", "zope==5"],
        dependencies=_LISTED,
        locked_dependencies=words,
    )
    entry = found["idna", "fields"]
    assert "version" not in entry.get("legacy", {})
    version = entry["field"]["version"]
    assert Path(version.pop("source")).name == Path(__file__).name
    assert version == {
        "asserter": cm.ORIGINATOR,
        "basis": cm.DECLARED,
        "kind": cm.KIND_CALLER,
        "package": "idna",
        **({} if rule is None else {"rule": rule}),
    }
    assert words not in json.dumps(entry)
    assert "locked_dependency" in found["main", "fields"]["legacy"]
    assert list(found["zope", "fields"]["legacy"]) == ["dependency"]
    assert "field" not in found["zope", "fields"]
    record = found.get(("idna", "conflict"))
    assert (record is None) is (rule is None)
    if record is not None:
        assert record["schema"].endswith("conflict/1")
        assert [side["value"] for side in record["candidates"]] == [">=4", "3.6"]


def test_a_locked_package_with_no_version_has_no_version_of_the_lock() -> None:
    """A caller's entry with no pin: its version is the environment's, or
    none, and its ``dependency`` entry still names the caller."""
    found = _statements(["packaging", "nowhere>=1", "z @ https://example.org/z.zip"])
    versions = {
        name: found[name, "fields"]["field"].get("version", {}).get("source")
        for name in ("packaging", "nowhere", "z")
    }
    assert versions == {"packaging": "installed metadata", "nowhere": None, "z": None}
    for name in versions:
        entry = found[name, "fields"]["field"]["dependency"]
        assert Path(entry["source"]).name == Path(__file__).name


def test_a_callers_declared_list_with_no_provenance_names_the_caller() -> None:
    """Never a default label, and no side of a conflict without a source."""
    found = _statements(["idna==3.6", "six==1.16.0"])
    for name in ("idna", "six"):
        entry = found[name, "fields"]["field"]["dependency"]
        assert Path(entry.pop("source")).name == Path(__file__).name
        assert entry == {
            "asserter": cm.ORIGINATOR,
            "basis": cm.DECLARED,
            "kind": cm.KIND_CALLER,
        }
        assert found[name, "conflict"]["schema"].endswith("conflict/2")
    six = found["six", "fields"]["field"]["version"]
    assert (six["method"], six["rule"]) == (cm.PARSED, cm.RULE_EXPLICIT_PIN)


@pytest.mark.parametrize(
    ("locked", "provenance"),
    [([], {}), (["idna==3.6"], {"locked_dependencies": _UV_LOCK})],
    ids=["no-lock", "its-own-entry"],
)
def test_the_caller_is_looked_up_only_for_a_list_with_no_entry(
    locked: list[str], provenance: dict[str, str]
) -> None:
    """The look-up walks the stack, which is no use to such a document."""
    with mock.patch.object(
        invocation, "caller_file", autospec=True, side_effect=AssertionError
    ) as looked_up:
        _statements(locked, dependencies=_LISTED, **provenance)
        looked_up.assert_not_called()
        with pytest.raises(AssertionError):
            _statements(locked, **provenance)
        if locked:
            with pytest.raises(AssertionError):
                _statements(locked, dependencies=_LISTED)


@pytest.mark.parametrize("declared", [True, False], ids=["declared", "locked"])
def test_a_placeholder_pin_has_no_version_entry(declared: bool) -> None:
    """The package has no version, so none is claimed."""
    pin = ["u===UNKNOWN"]
    project = ProjectMetadata(
        name="main",
        dependencies=pin if declared else [],
        locked_dependencies=[] if declared else pin,
    )
    doc = DocumentModel(project=project, creation_metadata=CREATED)
    graph = json.loads(build(doc, offline=True).to_json())["@graph"]
    (package,) = [element for element in graph if element.get("name") == "u"]
    assert "software_packageVersion" not in package
    (stated,) = [
        json.loads(element["statement"])
        for element in graph
        if element.get("subject") == package["spdxId"]
        and "provenance/fields" in element.get("statement", "")
    ]
    assert list(stated["field"]) == ["dependency"]


def test_no_list_no_look_up() -> None:
    """A project with no dependencies walks no stack."""
    doc = DocumentModel(project=ProjectMetadata(name="main"), creation_metadata=CREATED)
    with mock.patch.object(
        invocation, "caller_file", autospec=True, side_effect=AssertionError
    ) as looked_up:
        build(doc, offline=True)
    looked_up.assert_not_called()


def test_locked_versions_with_no_entry_are_the_callers() -> None:
    """:func:`add_dependencies` called with no entry of its lock."""
    exporter = Spdx3JsonExporter()
    add_dependencies(
        ["idna>=3"],
        _LISTED,
        "https://example.org/main",
        _make_ci(),
        "caller-lock",
        "1",
        exporter,
        offline=True,
        locked_versions={"idna": "3.6"},
    )
    (entry,) = [
        json.loads(found.statement or "")["field"]["version"]
        for found in exporter.object_set.objects
        if isinstance(found, spdx3.Annotation)
        and "provenance/fields" in (found.statement or "")
    ]
    assert Path(entry["source"]).name == Path(__file__).name
    assert (entry["kind"], entry["package"]) == (cm.KIND_CALLER, "idna")
