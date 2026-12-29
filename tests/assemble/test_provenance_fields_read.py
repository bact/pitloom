# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The merge's reader of a ``fields`` statement
(:mod:`pitloom.assemble.spdx3._provenance_fields_read`) on what the encoder
writes, and the claim model's reader beside it, a drift guard; the writer's
maps; and the comment's claim line.

See also: tests/assemble/test_fragments_generated.py (the merge).
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    build_provenance_comment,
)
from pitloom.assemble.spdx3._provenance_encoders import (
    PitloomEncoder,
    fields_statement,
)
from pitloom.assemble.spdx3._provenance_fields_read import fields_annotation
from pitloom.assemble.spdx3._provenance_minimal import (
    comment_provenance,
)
from pitloom.core import claim as cm
from pitloom.core.claim_entry import claim_entry
from pitloom.messages import CodedValueError
from tests.provenance_helpers import OLD_FIELDS_SCHEMA

_NAME = "Source: m.gguf | Field: general.name"


def _count() -> cm.ClaimText:
    return claim_entry(
        cm.Claim(
            field="parameter_count",
            source=cm.SourceRef(
                label="m.gguf", kind=cm.KIND_ARTIFACT_CONTENT, location="tensor_infos"
            ),
            asserter=cm.SBOM_TOOL,
            method=cm.DERIVED,
            technique=cm.TECHNIQUE_TENSOR_ELEMENT_SUM,
            basis=cm.DECLARED,
        )
    )


def _named(field: str) -> cm.ClaimText:
    source = cm.SourceRef(label="m.gguf", kind=cm.KIND_ARTIFACT_CONTENT)
    claim = cm.Claim(
        field=field, source=source, asserter=cm.ORIGINATOR, basis=cm.DECLARED
    )
    return claim_entry(claim)


def _written() -> dict[str, Any]:
    """The statement of three claims, as the encoder writes it."""
    entries: dict[str, str] = {"parameter_count": _count()}
    entries |= {name: _named(name) for name in ("name", "description")}
    statement: dict[str, Any] = json.loads(PitloomEncoder().encode(entries))
    return statement


def test_the_writer_puts_claims_under_field() -> None:
    statement = fields_statement(cm.FIELDS_SCHEMA, {"parameter_count": _count()})
    assert statement["schema"] == cm.FIELDS_SCHEMA
    assert list(statement["field"]) == ["parameter_count"] and "legacy" not in statement
    assert not cm.parse_fields_statement(statement).problems
    assert "field" not in fields_statement(cm.FIELDS_SCHEMA, {})


def test_an_entry_that_is_no_claim_is_refused() -> None:
    for entry in (cm.ClaimText("Nope"), _NAME):
        with pytest.raises(CodedValueError):
            fields_statement(cm.FIELDS_SCHEMA, {"x": entry})


def test_the_claims_are_read() -> None:
    found = fields_annotation(_written())
    assert found is not None
    entries = found.entries()
    assert sorted(entries) == ["description", "name", "parameter_count"]
    assert entries["parameter_count"].claim.basis == cm.DECLARED
    assert found.methods() == {
        "description": None,
        "name": None,
        "parameter_count": cm.TECHNIQUE_TENSOR_ELEMENT_SUM,
    }


def test_a_statement_empties_only_with_its_last_entry() -> None:
    found = fields_annotation(_written())
    assert found is not None
    assert not found.drop("parameter_count")
    assert not found.drop("name")
    assert found.drop("description") and "field" not in found.statement


@pytest.mark.parametrize(
    "more",
    [
        {"source_outcome": ["Source: x | Outcome: refused"]},
        {"stand_in": {"version": "stand-in-version"}},
    ],
    ids=["outcome", "mark"],
)
def test_another_map_keeps_the_statement(more: dict[str, Any]) -> None:
    found = fields_annotation({**_written(), **more})
    assert found is not None
    for name in ("parameter_count", "name", "description"):
        assert not found.drop(name)
    assert "field" not in found.statement
    if "stand_in" in more:  # a mark goes with its field
        assert found.drop("version")


@pytest.mark.parametrize(
    "statement",
    [
        None,
        [],
        {"schema": OLD_FIELDS_SCHEMA, "kind": "fields", "fields": {}},
        {"schema": OLD_FIELDS_SCHEMA, "kind": "fields", "field": {}},
        {"schema": cm.FIELDS_SCHEMA, "kind": "fields", "legacy": {}},
        {"schema": cm.RUN_SCHEMA, "kind": "run"},
    ],
    ids=[
        "null",
        "list",
        "earlier-release",
        "earlier-address",
        "unknown-key",
        "run-record",
    ],
)
def test_anything_else_is_no_fields_statement(statement: object) -> None:
    assert fields_annotation(statement) is None


def test_the_comment_is_the_claim_line() -> None:
    comment = build_provenance_comment({"parameter_count": _count()})
    assert comment == f"{CLAIM_COMMENT_PREFIX}parameter_count: {_count()}"


def test_the_claim_line_holds_only_what_minimal_keeps() -> None:
    """R-2s: a plain originator statement of a manifest is not on it."""
    plain = claim_entry(
        cm.Claim(
            field="name",
            source=cm.SourceRef(label="pyproject.toml", kind=cm.KIND_MANIFEST),
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
        )
    )
    kept = comment_provenance({"name": plain, "parameter_count": _count(), "x": _NAME})
    assert sorted(kept) == ["parameter_count", "x"]


def _with_bad_record() -> dict[str, Any]:
    """The statement with a record that breaks the claim model (an unknown
    key), a record with a value of the wrong type, and an entry that is no
    object."""
    statement = _written()
    statement["field"]["bad"] = {
        **statement["field"]["parameter_count"],
        "evidence": "measured",
    }
    statement["field"]["odd"] = {"basis": 7}
    statement["field"]["scalar"] = 5
    return statement


def _empty_map() -> dict[str, Any]:
    return {"schema": cm.FIELDS_SCHEMA, "kind": "fields", "field": {}}


def _numbered() -> dict[str, Any]:
    statement = _written()
    record = statement["field"]["parameter_count"]
    record["resolution"] = {"1": "r1", "12": "r2"}
    statement["field"]["hyphen"] = {**record, "resolution-1": "r1"}
    return statement


@pytest.mark.parametrize(
    "make",
    [_written, _with_bad_record, _empty_map, _numbered],
    ids=["plain", "bad-record", "empty-map", "numbered"],
)
def test_the_two_readers_of_a_statement_agree(make: Any) -> None:
    """Drift guard: the claim model's reader and the merge's read one
    statement alike."""
    statement = make()
    parsed = cm.parse_fields_statement(statement)
    found = fields_annotation(statement)
    assert found is not None
    assert found.entries() == dict(parsed.claims)
    assert bool(parsed.problems) is (make is not _written)


_DECLARED = {"asserter": "originator", "source": "p", "value": "MIT"}
_CONCLUDED = {"asserter": "sbom-tool", "method": "synthesized", "value": "MIT"}


def _of_licence(licence: object, **more: Any) -> dict[str, Any]:
    held = {"field": {"license": licence}, **more}
    return {"schema": cm.FIELDS_SCHEMA, "kind": "fields", **held}


@pytest.mark.parametrize(
    ("statement", "asserters", "left", "empty"),
    [
        (_of_licence([_DECLARED, _CONCLUDED]), 2, _DECLARED, False),
        (
            _of_licence([_DECLARED, _CONCLUDED, _DECLARED]),
            3,
            [_DECLARED, _DECLARED],
            False,
        ),
        (_of_licence(_DECLARED), 1, _DECLARED, False),
        (_of_licence(_CONCLUDED), 1, None, True),
        (_of_licence(_CONCLUDED, stand_in={"x": "stand-in-name"}), 1, None, False),
        # a record that cannot be read is kept as it is
        (_of_licence(["x", _CONCLUDED]), 1, "x", False),
        ({**_of_licence(_DECLARED), "field": 7}, 0, None, False),
    ],
    ids=["two", "three", "kept", "last", "last-claim", "unread", "no-map"],
)
def test_a_claim_of_a_list_is_dropped_alone(
    statement: dict[str, Any], asserters: int, left: object, empty: bool
) -> None:
    found = fields_annotation(statement)
    assert found is not None
    assert len(found.claims("license")) == asserters
    assert found.claims("no-such-field") == []
    gone = found.drop_claims("license", lambda c: c.claim.asserter == cm.SBOM_TOOL)
    assert gone is empty
    held = statement.get("field")
    assert (held.get("license") if isinstance(held, dict) else None) == left
