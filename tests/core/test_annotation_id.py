# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ids of Pitloom's Annotation records
(:mod:`pitloom.core.annotation_id`).

See also: tests/test_annotation_id_sites.py (which writers use them).
"""

from __future__ import annotations

import json
from uuid import uuid4

import pytest

from pitloom.core.annotation_id import (
    RECORD_KINDS,
    annotation_id,
    content_annotation_id,
    statement_kind,
)
from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.internal_error import InternalError
from pitloom.core.models import generate_spdx_id, reserve_spdx_ids

_DOC = "https://spdx.org/spdxdocs/demo-1"


@pytest.fixture(name="doc_uuid")
def _doc_uuid() -> str:
    """A document of its own: the counts are per process."""
    return str(uuid4())


def test_each_kind_has_a_count_of_its_own(doc_uuid: str) -> None:
    namespace = f"https://spdx.org/spdxdocs/demo-{doc_uuid}"
    kinds = ["fields", "run", "fields", "artifact-metadata", "fields", "run"]
    assert [annotation_id(kind, "demo", doc_uuid) for kind in kinds] == [
        f"{namespace}#Annotation-{tail}"
        for tail in ("fields-1", "run-1", "fields-2")
        + ("artifact-metadata-1", "fields-3", "run-2")
    ]
    # The count of the bare form is another one.
    assert generate_spdx_id("Annotation", "demo", doc_uuid).endswith("#Annotation-1")


def test_a_number_a_registry_holds_is_skipped(doc_uuid: str) -> None:
    """The last ``-<n>`` is the number, whatever hyphens the kind has."""
    held = f"https://spdx.org/spdxdocs/demo-{doc_uuid}#Annotation-artifact-metadata-1"
    reserve_spdx_ids("demo", doc_uuid, [held])
    minted = annotation_id("artifact-metadata", "demo", doc_uuid)
    assert minted.endswith("#Annotation-artifact-metadata-2")
    assert annotation_id("fields", "demo", doc_uuid).endswith("#Annotation-fields-1")


def test_a_record_of_a_merge_is_named_by_its_content() -> None:
    """As literals: an id is an output."""
    first = content_annotation_id(_DOC, "run", "{}")
    assert first == f"{_DOC}#Annotation-run-44136fa355b3678a"
    assert content_annotation_id(_DOC, "run", "{}") == first
    assert content_annotation_id(_DOC, "run", "[]") != first
    assert content_annotation_id(_DOC, "fields", "{}") == first.replace("run", "fields")
    # An id read from a file may hold a lone surrogate.
    odd = content_annotation_id(_DOC, "fields", "\ud800")
    assert odd == f"{_DOC}#Annotation-fields-91a681b998555fb4"


@pytest.mark.parametrize("kind", ["", "Fields", "note"])
def test_a_kind_no_record_has_is_refused(kind: str, doc_uuid: str) -> None:
    with pytest.raises(InternalError):
        annotation_id(kind, "demo", doc_uuid)
    with pytest.raises(InternalError):
        content_annotation_id(_DOC, kind, "{}")


def test_the_kinds_are_those_of_the_records_written() -> None:
    kinds = {"artifact-metadata", "conflict", "enrichment", "fields"}
    assert RECORD_KINDS == kinds | {"run", "unification"}


@pytest.mark.parametrize("kind", sorted(RECORD_KINDS))
def test_the_kind_of_a_statement_is_read_back(kind: str) -> None:
    schema = f"{SCHEMA_BASE}{kind}/1"
    assert statement_kind(json.dumps({"schema": schema, "kind": kind})) == kind


@pytest.mark.parametrize(
    "statement",
    [
        None,
        "",
        "prose",
        "[" * 100_000,
        "[]",
        json.dumps({"kind": "fields"}),
        json.dumps({"schema": SCHEMA_BASE + "fields/2"}),
        json.dumps({"schema": SCHEMA_BASE + "note/1", "kind": "note"}),
        json.dumps({"schema": SCHEMA_BASE + "fields/2", "kind": ["fields"]}),
        json.dumps({"schema": 1, "kind": "fields"}),
        json.dumps({"schema": "https://example.org/fields/2", "kind": "fields"}),
        json.dumps({"schema": SCHEMA_BASE + "run/1", "kind": "fields"}),
        json.dumps({"schema": SCHEMA_BASE + "fields", "kind": "fields"}),
    ],
    ids=["none", "empty", "prose", "deep", "list", "no-schema", "no-kind"]
    + [
        "unknown-kind",
        "kind-list",
        "schema-number",
        "other-tool",
        "other-kind",
        "no-version",
    ],
)
def test_no_other_statement_has_a_kind(statement: str | None) -> None:
    assert statement_kind(statement) is None
