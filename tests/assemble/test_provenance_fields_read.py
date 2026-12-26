# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Both versions of a ``fields`` statement read alike: the merge's reader
(:mod:`pitloom.assemble.spdx3._provenance_fields_read`) on one provenance
map written as version 1 (an earlier release) and as version 2 (the
encoder), a drift guard; the version 2 writer's maps; and the comment's
two lines.

See also: tests/assemble/test_fragments_generated.py (the merge on both
versions).
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    PROVENANCE_COMMENT_PREFIX,
    build_provenance_comment,
)
from pitloom.assemble.spdx3._provenance_encoders import (
    PitloomV2Encoder,
    fields_statement,
)
from pitloom.assemble.spdx3._provenance_fields_read import fields_annotation
from pitloom.assemble.spdx3._provenance_minimal import (
    comment_provenance,
)
from pitloom.core import claim as cm
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.provenance import parse_provenance_value

_NAME = "Source: m.gguf | Field: general.name"
_GENERATED = "Source: Pitloom generator | Method: file_name_stem"
_OLD_COUNT = "Source: m.gguf | Field: tensor_infos | Method: tensor_element_sum"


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


def _provenance() -> dict[str, str]:
    return {"name": _NAME, "description": _GENERATED, "parameter_count": _count()}


def _v1() -> dict[str, Any]:
    """The same map as an earlier release wrote it: every entry parsed, the
    count in its old words."""
    provenance = {**_provenance(), "parameter_count": _OLD_COUNT}
    return {
        "schema": cm.FIELDS_SCHEMA_V1,
        "kind": "fields",
        "fields": {f: parse_provenance_value(s) for f, s in provenance.items()},
    }


def _v2() -> dict[str, Any]:
    statement: dict[str, Any] = json.loads(PitloomV2Encoder().encode(_provenance()))
    return statement


def test_the_writer_puts_claims_under_fields_and_the_rest_under_legacy() -> None:
    statement = _v2()
    assert statement["schema"] == cm.FIELDS_SCHEMA_V2
    assert list(statement["field"]) == ["parameter_count"]
    assert statement["legacy"] == {
        "name": {"source": "m.gguf", "location": "general.name"},
        "description": {"source": "Pitloom generator", "method": "file_name_stem"},
    }
    assert not cm.parse_fields_statement_v2(statement).problems


@pytest.mark.parametrize(
    ("provenance", "maps"),
    [({"name": _NAME}, ["legacy"]), ({"parameter_count": _count()}, ["field"])],
    ids=["legacy-only", "claims-only"],
)
def test_an_empty_map_is_left_out(provenance: dict[str, str], maps: list[str]) -> None:
    statement = fields_statement(cm.FIELDS_SCHEMA_V2, provenance)
    assert [k for k in ("field", "legacy") if k in statement] == maps


def test_a_claim_string_that_does_not_read_is_a_programming_error() -> None:
    with pytest.raises(InternalError):
        fields_statement(cm.FIELDS_SCHEMA_V2, {"x": cm.ClaimText("Nope")})


@pytest.mark.parametrize("version", [_v1, _v2], ids=["v1", "v2"])
def test_both_versions_read_alike(version: Any) -> None:
    """The drift guard: one map, two versions, the same fields; an entry of
    today's form names no technique in either; the claim of v2 parsed, its
    basis and technique read."""
    found = fields_annotation(version())
    assert found is not None
    entries = found.entries()
    assert sorted(entries) == ["description", "name", "parameter_count"]
    assert found.methods()["description"] is None
    count = entries["parameter_count"]
    if isinstance(count, cm.ParsedClaim):
        assert count.claim.basis == cm.DECLARED and found.version == 2
        assert found.methods()["parameter_count"] == cm.TECHNIQUE_TENSOR_ELEMENT_SUM
    else:
        assert found.methods()["parameter_count"] is None
        assert count["method"] == "tensor_element_sum" and found.version == 1


@pytest.mark.parametrize("version", [_v1, _v2], ids=["v1", "v2"])
def test_a_statement_empties_only_with_its_last_entry(version: Any) -> None:
    found = fields_annotation(version())
    assert found is not None
    assert not found.drop("parameter_count")
    assert not found.drop("name")
    assert found.drop("description")


def test_an_emptied_v2_map_goes_and_sources_keep_the_statement() -> None:
    statement = _v2()
    statement["source_outcome"] = [
        "Source: x | Kind: artifact-content | Outcome: refused"
    ]
    found = fields_annotation(statement)
    assert found is not None
    assert not found.drop("parameter_count")
    assert "field" not in found.statement
    found.drop("name")
    assert not found.drop("description") and "legacy" not in found.statement


@pytest.mark.parametrize(
    "statement",
    [
        None,
        [],
        {"schema": "https://pitloom.dev/provenance/fields/1", "fields": {}},
        {"schema": cm.FIELDS_SCHEMA_V1, "fields": []},
        {"schema": cm.RUN_SCHEMA, "kind": "run"},
    ],
    ids=["null", "list", "old-host", "v1-fields-not-object", "run-record"],
)
def test_anything_else_is_no_fields_statement(statement: object) -> None:
    assert fields_annotation(statement) is None


def test_the_comment_has_todays_line_then_the_claim_line() -> None:
    comment = build_provenance_comment(_provenance())
    assert comment is not None
    old, new = comment.split("\n")
    assert old.startswith(PROVENANCE_COMMENT_PREFIX) and "parameter_count" not in old
    assert new == f"{CLAIM_COMMENT_PREFIX}parameter_count: {_count()}"


def test_the_claim_line_holds_only_what_minimal_keeps() -> None:
    """R-2s: a plain originator statement of a manifest is not on it."""
    plain = claim_entry(
        cm.Claim(
            field="name",
            source=cm.SourceRef(label="pyproject.toml", kind=cm.KIND_ARTIFACT_CONTENT),
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
        )
    )
    kept = comment_provenance({"name": plain, "parameter_count": _count(), "x": _NAME})
    assert sorted(kept) == ["parameter_count", "x"]


def _with_bad_record() -> dict[str, Any]:
    """The statement with a record that breaks the claim model (a version 1
    key, ``evidence``), a record with a value of the wrong type, and an
    entry that is no object in each map."""
    statement = _v2()
    statement["field"]["bad"] = {
        **statement["field"]["parameter_count"],
        "evidence": "measured",
    }
    statement["field"]["odd"] = {"basis": 7}
    statement["field"]["scalar"] = 5
    statement["legacy"]["scalar_legacy"] = "text"
    return statement


def _empty_maps() -> dict[str, Any]:
    return {"schema": cm.FIELDS_SCHEMA_V2, "kind": "fields", "field": {}, "legacy": {}}


def _legacy_only() -> dict[str, Any]:
    return {k: v for k, v in _v2().items() if k != "field"}


def _numbered() -> dict[str, Any]:
    statement = _v2()
    record = statement["field"]["parameter_count"]
    record["resolution"] = {"1": "r1", "12": "r2"}
    statement["field"]["hyphen"] = {**record, "resolution-1": "r1"}
    return statement


def _in_both_maps() -> dict[str, Any]:
    statement = _v2()
    statement["legacy"]["parameter_count"] = {"source": "m.gguf"}
    return statement


@pytest.mark.parametrize(
    "make",
    [_v2, _with_bad_record, _empty_maps, _legacy_only, _numbered, _in_both_maps],
    ids=["plain", "bad-record", "empty-maps", "legacy-only", "numbered", "both-maps"],
)
def test_the_two_readers_of_a_v2_statement_agree(make: Any) -> None:
    """Drift guard: the claim model's reader and the merge's read one
    statement alike (the fields of each map, the claims parsed the same);
    a field in both maps is in neither."""
    statement = make()
    parsed = cm.parse_fields_statement_v2(statement)
    found = fields_annotation(statement)
    assert found is not None
    entries = found.entries()
    claims = {n: e for n, e in entries.items() if isinstance(e, cm.ParsedClaim)}
    legacy = {n: e for n, e in entries.items() if not isinstance(e, cm.ParsedClaim)}
    assert found.version == 2
    assert claims == dict(parsed.claims)
    assert legacy == {n: dict(e) for n, e in parsed.legacy.items()}
    if make is _in_both_maps:
        assert "parameter_count" not in entries
    expect_problems = make in (_with_bad_record, _empty_maps, _numbered, _in_both_maps)
    assert bool(parsed.problems) is expect_problems


_DECLARED = {"asserter": "originator", "source": "p", "value": "MIT"}
_CONCLUDED = {"asserter": "sbom-tool", "method": "synthesized", "value": "MIT"}


def _of_licence(version: int, licence: object, **more: Any) -> dict[str, Any]:
    if version == 1:
        return {
            "schema": cm.FIELDS_SCHEMA_V1,
            "kind": "fields",
            "fields": {"license": licence},
        }
    held = {"field": {"license": licence}, **more}
    return {"schema": cm.FIELDS_SCHEMA_V2, "kind": "fields", **held}


@pytest.mark.parametrize(
    ("statement", "asserters", "left", "empty"),
    [
        (_of_licence(2, [_DECLARED, _CONCLUDED]), 2, _DECLARED, False),
        (
            _of_licence(2, [_DECLARED, _CONCLUDED, _DECLARED]),
            3,
            [_DECLARED, _DECLARED],
            False,
        ),
        (_of_licence(2, _DECLARED), 1, _DECLARED, False),
        (_of_licence(2, _CONCLUDED), 1, None, True),
        (_of_licence(2, _CONCLUDED, legacy={"x": {"source": "a"}}), 1, None, False),
        # a record that cannot be read is kept as it is
        (_of_licence(2, ["x", _CONCLUDED]), 1, "x", False),
        (_of_licence(1, {"source": "p"}), 0, {"source": "p"}, False),
    ],
    ids=["two", "three", "kept", "last", "last-claim", "unread", "version-1"],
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
    held = statement.get("fields") or statement.get("field") or {}
    assert held.get("license") == left
