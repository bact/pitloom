# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The flip rule of a merge holds for project metadata: a ``fields/1``
statement of an earlier release and the claim form of the same package
(renamed fields, URL parts, ruled drops, turned-round labels, two claims
for two files, stand-in marks) give the claim form when it loses nothing,
in either order, and the comment keeps one form per field.

See also: tests/assemble/test_fragments_flip.py (the rule on content
facts).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom, generate_project_sbom
from pitloom.assemble.spdx3._fragments_flip import (
    newer_fields_statement,
    one_comment_form,
)
from pitloom.assemble.spdx3._fragments_flip_project import (
    claims_standing_for,
    entry_kept,
    same_fact,
)
from pitloom.assemble.spdx3.fragments import _merge_comment
from pitloom.core import claim as cm
from pitloom.core.provenance import ProvenanceConfig

_M = {"asserter": "originator", "basis": "declared", "kind": "manifest"}
_CFG = "setup.cfg"

#: The setuptools fixture's statements: as 0.25.x wrote it, as now.
_OLD = {
    "authors": {"location": "metadata.author/author_email", "source": _CFG},
    "dependencies": {"location": "options.install_requires", "source": _CFG},
    "description": {"location": "metadata.description", "source": _CFG},
    "keywords": {"location": "metadata.keywords", "source": _CFG},
    "name": {"location": "metadata.name", "source": _CFG},
    "readme": {"location": "metadata.long_description", "source": _CFG},
    "requires_python": {"location": "options.python_requires", "source": _CFG},
    "urls": {"location": "metadata.url/project_urls", "source": _CFG},
    "version": {"location": "metadata.version", "source": _CFG},
}
_NEW_FIELD = {
    "author": {
        **_M,
        "location": ["metadata.author", "metadata.author_email"],
        "source": _CFG,
    },
    "description": {**_M, "location": "metadata.description", "source": _CFG},
    "name": {**_M, "location": "metadata.name", "source": _CFG},
    "project_url.Homepage": {**_M, "location": "metadata.url", "source": _CFG},
    "version": {**_M, "location": "metadata.version", "source": _CFG},
}
_NEW_LEGACY = {"dependencies": _OLD["dependencies"]}


def _v1(fields: dict[str, Any]) -> str:
    return json.dumps(
        {"schema": cm.FIELDS_SCHEMA_V1, "kind": "fields", "fields": fields}
    )


def _v2(field: dict[str, Any], legacy: dict[str, Any], **marks: str) -> str:
    statement: dict[str, Any] = {"schema": cm.FIELDS_SCHEMA_V2, "kind": "fields"}
    if field:
        statement["field"] = field
    if legacy:
        statement["legacy"] = legacy
    if marks:
        statement["stand_in"] = marks
    return json.dumps(statement)


@pytest.mark.parametrize("order", ["old-first", "new-first"])
def test_the_claim_form_of_a_project_is_kept(order: str) -> None:
    old, new = _v1(_OLD), _v2(_NEW_FIELD, _NEW_LEGACY)
    pair = (old, new) if order == "old-first" else (new, old)
    assert newer_fields_statement(*pair) == new


_SDIST = "flit-4.0.2.tar.gz"
_CORE = {"asserter": "originator", "basis": "declared", "kind": "core-metadata"}


def test_turned_round_labels_and_stand_in_marks() -> None:
    old = _v1(
        {
            "name": {"file": _SDIST, "source": "sdist PKG-INFO"},
            "version": {"file": "PKG-INFO", "source": "demo.egg-info"},
            "description": {"method": "synthetic environment root", "source": "x"},
            "urls": {"file": _SDIST, "source": "sdist PKG-INFO"},
        }
    )
    new = _v2(
        {
            "name": {
                **_CORE,
                "container": _SDIST,
                "location": "Name",
                "source": "PKG-INFO",
            },
            "version": {
                **_CORE,
                "container": "demo.egg-info",
                "location": "Version",
                "source": "PKG-INFO",
            },
        },
        {},
        description="stand-in-root",
    )
    assert newer_fields_statement(old, new) == new


def test_two_claims_for_a_joint_label() -> None:
    old = _v1({"authors": {"location": "a, b", "source": "setup.py, setup.cfg"}})
    claims = [
        {
            **_M,
            "location": "author",
            "method": "parsed",
            "source": "setup.py",
            "technique": "call-keyword",
        },
        {**_M, "location": "metadata.author_email", "source": _CFG},
    ]
    assert newer_fields_statement(old, _v2({"author": claims}, {})) is not None


@pytest.mark.parametrize(
    "new",
    [
        _v2({k: v for k, v in _NEW_FIELD.items() if k != "author"}, _NEW_LEGACY),
        _v2({**_NEW_FIELD, "name": {**_M, "source": "pyproject.toml"}}, _NEW_LEGACY),
        _v2(_NEW_FIELD, {"dependencies": {"source": "other"}}),
        _v2({**_NEW_FIELD, "author": [{"source": 1}, {}]}, _NEW_LEGACY),
        _v2(_NEW_FIELD, _NEW_LEGACY, name="stand-in-root"),
    ],
    ids=[
        "field-lost",
        "other-source",
        "legacy-differs",
        "unreadable-list",
        "mark-not-old",
    ],
)
def test_a_claim_form_that_loses_something_is_not_preferred(new: str) -> None:
    assert newer_fields_statement(_v1(_OLD), new) is None


def test_an_entry_that_is_not_an_object_is_lost() -> None:
    assert newer_fields_statement(_v1({"name": "x"}), _v2(_NEW_FIELD, {})) is None


def test_the_project_helpers() -> None:
    assert claims_standing_for("urls", ["project_url.A", "name"]) == ["project_url.A"]
    assert claims_standing_for("authors", ["author", "name"]) == ["author"]
    assert not same_fact({"source": _CFG}, [])
    assert entry_kept("urls", {"source": _CFG}, {}, {})
    assert not entry_kept("name", {"source": _CFG}, {}, {})
    stand_in = {"source": "Pitloom generator", "method": "synthetic environment root"}
    assert entry_kept("name", stand_in, {}, {"name": "stand-in-root"})
    assert not entry_kept("name", {"source": "x"}, {}, {"name": "stand-in-root"})


def test_the_comment_keeps_one_form_per_project_field() -> None:
    old = (
        "Metadata provenance: name: Source: setup.cfg | Field: metadata.name; "
        "readme: Source: setup.cfg | Field: metadata.long_description; "
        "urls: Source: setup.cfg | Field: metadata.url/project_urls; "
        "license: Source: setup.cfg | Field: metadata.license; "
        "version: Source: Pitloom generator | Method: synthetic environment root"
    )
    new = (
        "Metadata provenance/2: name: Source: setup.cfg | Kind: manifest | "
        "Location: metadata.name | Asserter: originator | Basis: declared; "
        "version: Technique: stand-in-root; author: Source: | Kind: nonsense"
    )
    assert one_comment_form(f"{old}\n{new}") == (
        "Metadata provenance: license: Source: setup.cfg | Field: metadata.license\n"
        + new
    )
    assert one_comment_form(old) == old.replace(
        "readme: Source: setup.cfg | Field: metadata.long_description; ", ""
    )


_README = "readme: Source: setup.cfg | Field: metadata.long_description"
_LICENSE = "license: Source: setup.cfg | Field: metadata.license"


@pytest.mark.parametrize(
    ("comment", "expected"),
    [
        (f"x\nMetadata provenance: {_README}", "x"),
        (
            f"Metadata provenance: {_README}; {_LICENSE}; keywords: Source: a",
            f"Metadata provenance: {_LICENSE}",
        ),
        (f"Metadata provenance: {_LICENSE}", f"Metadata provenance: {_LICENSE}"),
        ("Metadata provenance/2: requires_python: Source: a | Kind: manifest", ""),
    ],
    ids=["retired-alone", "retired-beside-kept", "kept-untouched", "retired-claim"],
)
def test_a_merged_comment_drops_the_retired_fields(comment: str, expected: str) -> None:
    """Ruled 2026-12-09: a field Pitloom no longer writes leaves a merged
    comment line, whichever line holds it; a line left empty goes."""
    assert one_comment_form(comment) == expected


_PROJECT = (
    "[metadata]\nname = flipdemo\nversion = 1.0\ndescription = d\n"
    "author = Ann\nauthor_email = ann@example.org\nurl = https://h.example\n"
    "keywords = k\n[options]\npython_requires = >=3.10\n"
)


def _old_release(graph: list[dict[str, Any]], root: str) -> list[dict[str, Any]]:
    """*graph* with the main package's provenance as 0.25.x wrote it."""
    old = {**_OLD, "urls": {"location": "metadata.url/project_urls", "source": _CFG}}
    del old["dependencies"]
    copied = []
    for element in graph:
        element = dict(element)
        if element.get("subject") == root and "fields" in element.get("statement", ""):
            element["statement"] = _v1(old)
        if element.get("spdxId") == root:
            parts = [
                f"{k}: Source: {_CFG} | Field: {v['location']}" for k, v in old.items()
            ]
            element["comment"] = "Metadata provenance: " + "; ".join(parts)
        copied.append(element)
    return copied


def _new_fragment(tmp_path: Path) -> dict[str, Any]:
    """The SBOM of a small setuptools project, both forms, full detail."""
    project = tmp_path / "flipdemo"
    project.mkdir()
    (project / "setup.cfg").write_text(_PROJECT, encoding="utf-8")
    out = tmp_path / "new.json"
    generate_project_sbom(
        project,
        output_path=out,
        offline=True,
        provenance=ProvenanceConfig(format="both", detail="full"),
    )
    document: dict[str, Any] = json.loads(out.read_text(encoding="utf-8"))
    return document


@pytest.mark.platform
@pytest.mark.parametrize("old_first", [True, False], ids=["old-first", "new-first"])
def test_a_merge_of_an_old_and_a_new_project_fragment(
    old_first: bool, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    document = _new_fragment(tmp_path)
    graph = document["@graph"]
    (sbom,) = [e for e in graph if e["type"] == "software_Sbom"]
    root = sbom["rootElement"][0]
    folder = tmp_path / "fragments"
    folder.mkdir()
    names = ("a.json", "b.json") if old_first else ("b.json", "a.json")
    for name, nodes in zip(names, (_old_release(graph, root), graph), strict=True):
        (folder / name).write_text(json.dumps({**document, "@graph": nodes}))
    with caplog.at_level(logging.WARNING):
        merged = json.loads(generate_merged_sbom(folder))["@graph"]
    assert "fragment-conflict" not in caplog.text
    statements = [
        json.loads(e["statement"])
        for e in merged
        if e["type"] == "Annotation" and e["subject"] == root
    ]
    fields = [s for s in statements if s.get("kind") == "fields"]
    assert [s["schema"] for s in fields] == [cm.FIELDS_SCHEMA_V2]
    assert "author" in fields[0]["field"]
    # The claim form's comment holds only what `minimal` keeps (none of
    # these plain manifest claims), so no `/2` entry covers an old one: the
    # old line stays, less the fields Pitloom no longer writes.
    (package,) = [e for e in merged if e.get("spdxId") == root]
    assert package["comment"].count("Field: metadata.name") == 1
    assert "Metadata provenance/2:" not in package["comment"]
    for retired in ("readme:", "keywords:", "requires_python:"):
        assert retired not in package["comment"]


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        (None, f"Metadata provenance: {_README}", None),
        (
            f"Metadata provenance: {_README}; {_LICENSE}",
            None,
            f"Metadata provenance: {_LICENSE}",
        ),
        ("note", "note", "note"),
        (None, None, "untouched"),
    ],
    ids=["only-retired", "one-side", "equal", "none"],
)
def test_a_merged_element_comment_drops_retired_fields(
    first: str | None, second: str | None, expected: str | None
) -> None:
    package = spdx3.software_Package(
        spdxId="urn:x:p", name="p", creationInfo="_:c", comment="untouched"
    )
    _merge_comment(package, first, second)
    assert package.comment == expected
