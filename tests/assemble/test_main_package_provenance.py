# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The main package's provenance as written: an entry is about a value the
SBOM holds, a field under the SBOM's name, the URL table per used part, a
placeholder name marked; and the encoders' and comment's handling of an
entry that keeps its claims and of a stand-in mark.

See also: ``tests/assemble/test_project_provenance_routes.py`` (every
route, end to end).
"""

from __future__ import annotations

import json

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._document_main_package import used_url_labels
from pitloom.assemble.spdx3._main_authors import holds_originator
from pitloom.assemble.spdx3._main_package_provenance import (
    RETIRED_FIELDS,
    held_project_provenance,
)
from pitloom.assemble.spdx3._provenance_comment import build_provenance_comment
from pitloom.assemble.spdx3._provenance_encoders import (
    PitloomV2Encoder,
)
from pitloom.assemble.spdx3._provenance_fields_read import fields_annotation
from pitloom.assemble.spdx3._provenance_minimal import (
    filter_high_signal,
)
from pitloom.core import claim as cm
from pitloom.core.claim import entry as ce
from pitloom.core.field_origin import stated_claim, table_entry
from pitloom.core.legacy_entry import claims_entry, stand_in_mark
from pitloom.core.project import ProjectMetadata
from pitloom.messages import CodedValueError


def _claim(field: str, location: str, kind: cm.SourceKind = "manifest") -> cm.Claim:
    return stated_claim(
        field, cm.SourceRef(label="pyproject.toml", kind=kind, location=location)
    )


def _entry(field: str, location: str) -> ce.ClaimEntry:
    return claims_entry(_claim(field, location))


def _urls(*labels: str) -> ce.ClaimEntry:
    return table_entry(
        _claim("urls", "project.urls"),
        [(label, _claim("urls", f"project.urls.{label}")) for label in labels],
    )


def _package(**values: object) -> spdx3.software_Package:
    package = spdx3.software_Package(spdxId="urn:x:p", name="p", creationInfo="_:c")
    for key, value in values.items():
        setattr(package, key, value)
    return package


def test_held_entries_named_as_the_sbom_names_them() -> None:
    urls = {"Homepage": "h", "Source": "s", "Docs": "d"}
    metadata = ProjectMetadata(
        name="p",
        version="1",
        authors=[{"name": "Ann"}],
        urls=urls,
        provenance={
            "name": _entry("name", "project.name"),
            "version": _entry("version", "project.version"),
            "description": _entry("description", "project.description"),
            "authors": _entry("authors", "project.authors"),
            "urls": _urls("Homepage", "Source", "Docs"),
            "readme": _entry("readme", "project.readme"),
            "keywords": _entry("keywords", "project.keywords"),
            "requires_python": "Source: pyproject.toml | Field: x",
            "license": "Source: pyproject.toml | Field: project.license",
        },
    )
    held = held_project_provenance(
        metadata,
        _package(
            software_packageVersion="1",
            description="d",
            software_downloadLocation="s",
        ),
    )
    assert list(held) == [
        "name",
        "version",
        "description",
        "author",
        "project_url.Homepage",
        "project_url.Source",
        "license",
    ]
    assert held["author"] is metadata.provenance["authors"]
    assert held["license"] == "Source: pyproject.toml | Field: project.license"
    assert isinstance(held["project_url.Source"], ce.ClaimEntry)
    assert RETIRED_FIELDS.isdisjoint(held)


def test_entries_of_values_the_package_lacks_are_left_out() -> None:
    metadata = ProjectMetadata(
        name="p",
        authors=[{"name": " "}],
        urls={"Docs": "d"},
        provenance={
            "version": _entry("version", "project.version"),
            "description": _entry("description", "project.description"),
            "authors": _entry("authors", "project.authors"),
            "urls": _urls("Docs"),
        },
    )
    assert not held_project_provenance(metadata, _package())


def test_placeholder_name_marked() -> None:
    held = held_project_provenance(ProjectMetadata(name="unknown"), _package())
    assert held == {"name": "stand-in-name"}
    assert isinstance(held["name"], ce.StandInText)
    named = ProjectMetadata(
        name="unknown", provenance={"name": _entry("name", "project.name")}
    )
    assert not isinstance(
        held_project_provenance(named, _package())["name"], ce.StandInText
    )


def test_urls_entry_without_claims_is_a_coded_error() -> None:
    metadata = ProjectMetadata(
        name="p", urls={"Homepage": "h"}, provenance={"urls": "Source: x"}
    )
    with pytest.raises(CodedValueError, match="urls: .*no-claim"):
        held_project_provenance(metadata, _package())


@pytest.mark.parametrize(
    ("urls", "located", "labels"),
    [
        ({"Source": "s", "Homepage": "h"}, "s", {"Source", "Homepage"}),
        ({"Homepage": "h"}, "h", {"Homepage"}),
        ({"Source": "s", "homepage": "h"}, "s", {"Source"}),
        ({"Source": "", "Homepage": ""}, None, set()),
        ({"Source": "s", "Homepage": "h"}, "https://f/x.whl", {"Homepage"}),
        ({"Source": "s"}, None, set()),
        ({"Source": "UNKNOWN", "Homepage": "h"}, "h", {"Homepage"}),
        ({"Source": "s", "Homepage": "UNKNOWN"}, "s", {"Source"}),
    ],
    ids=[
        "both",
        "homepage",
        "source-only",
        "blank",
        "file-fetched",
        "none-held",
        "source-placeholder",
        "homepage-placeholder",
    ],
)
def test_used_url_labels(
    urls: dict[str, str], located: str | None, labels: set[str]
) -> None:
    """The download location's label counts only when the package holds that
    label's URL: a downloaded archive's is the file fetched."""
    assert used_url_labels(urls, located) == labels


def test_holds_originator() -> None:
    assert not holds_originator(ProjectMetadata(name="p", authors=[{"name": ""}]))
    assert holds_originator(ProjectMetadata(name="p", authors=[{"email": "a@b"}]))


def _two_files() -> ce.ClaimEntry:
    return claims_entry(
        _claim("author", "author"),
        stated_claim(
            "author",
            cm.SourceRef(
                label="setup.cfg",
                kind=cm.KIND_MANIFEST,
                location=("metadata.author", "metadata.author_email"),
            ),
        ),
    )


def test_statement_writes_claim_lists_and_stand_in_marks() -> None:
    mark = stand_in_mark(
        cm.StandIn(field="name", technique=cm.STAND_IN_ROOT, value="r")
    )
    provenance = {"author": _two_files(), "name": mark, "license": "Source: x"}
    text = PitloomV2Encoder().encode(provenance)
    statement = json.loads(text)
    assert statement["stand_in"] == {"name": "stand-in-root"}
    assert [r["source"] for r in statement["field"]["author"]] == [
        "pyproject.toml",
        "setup.cfg",
    ]
    assert statement["field"]["author"][1]["location"] == [
        "metadata.author",
        "metadata.author_email",
    ]
    read = cm.parse_fields_statement_v2(statement)
    assert not read.problems
    assert read.stand_ins == {"name": "stand-in-root"}
    found = fields_annotation(statement)
    assert found is not None
    assert not found.drop("name")
    assert "stand_in" not in found.statement


def test_comment_writes_one_part_per_claim_and_the_mark() -> None:
    mark = stand_in_mark(
        cm.StandIn(field="version", technique=cm.STAND_IN_ROOT, value="0")
    )
    comment = build_provenance_comment({"author": _two_files(), "version": mark})
    assert comment == (
        "Metadata provenance/2: author: Source: pyproject.toml | Kind: manifest"
        " | Location: author | Asserter: originator | Basis: declared; "
        "author: Source: setup.cfg | Kind: manifest | Location: metadata.author,"
        " metadata.author_email | Asserter: originator | Basis: declared; "
        "version: Technique: stand-in-root"
    )


def test_minimal_by_kind_and_marks() -> None:
    core = stated_claim(
        "name",
        cm.SourceRef(
            label="PKG-INFO", kind=cm.KIND_CORE_METADATA, location="Name", container="a"
        ),
    )
    backend = _claim("name", "project.name", cm.KIND_BUILD_BACKEND)
    classifier = _claim("license", "classifiers")
    mark = stand_in_mark(
        cm.StandIn(field="name", technique=cm.STAND_IN_NAME, value="unknown")
    )
    provenance: dict[str, str] = {
        "manifest": _entry("name", "project.name"),
        "backend": claims_entry(backend),
        "core": claims_entry(core),
        "two": claims_entry(_claim("a", "a"), core),
        "list": claims_entry(
            _claim("a", "a"),
        ),
        "classifier": claims_entry(classifier),
        "mark": mark,
    }
    assert set(filter_high_signal(provenance)) == {"core", "two", "classifier", "mark"}
