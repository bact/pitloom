# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The release sweep (``scripts/release_sweep``): what it reads of an SBOM,
the kinds of difference.

See also: ``test_release_sweep_report.py`` (the rules, the report),
``test_release_sweep_run.py`` (the runs, the bisection, the tool).
"""

import json
from types import SimpleNamespace
from typing import Any

import pytest

ID = "https://spdx.org/spdxdocs/x"


def _sbom(*nodes: dict[str, Any]) -> bytes:
    return json.dumps({"@graph": list(nodes)}).encode()


def _package(name: str = "demo", at: str = "P-1", **props: Any) -> dict[str, Any]:
    held = {"type": "software_Package", "spdxId": f"{ID}#{at}", "name": name}
    return {**held, **props}


def _said(kind: str, at: str = "P-1", **statement: Any) -> dict[str, Any]:
    schema = statement.pop("schema", f"https://pitloom.dev/provenance/{kind}/1")
    return {
        "type": "Annotation",
        "spdxId": f"{ID}#Annotation-{kind}-1",
        "subject": f"{ID}#{at}",
        "statement": json.dumps({"kind": kind, "schema": schema, **statement}),
    }


def _now(kind: str, at: str = "P-1", **statement: Any) -> dict[str, Any]:
    """A statement of the present release."""
    schema = f"https://example.org/provenance/{kind}/1"
    return _said(kind, at, **{"schema": schema, **statement})


def _edge(kind: str, to: list[str] | str, **props: Any) -> dict[str, Any]:
    ends = {"from": f"{ID}#P-1", "to": to, "relationshipType": kind}
    return {"type": "Relationship", "spdxId": f"{ID}#R-1", **ends, **props}


def _facts(rs: SimpleNamespace, *nodes: dict[str, Any]) -> dict[str, list[str]]:
    """The facts but the ids and elements, as ``part subject name``."""
    held: dict[Any, list[str]] = rs.read.read_facts(_sbom(*nodes))
    return {
        " ".join(fact): values
        for fact, values in held.items()
        if fact.part not in ("ids", "element")
    }


def _outcome(rs: SimpleNamespace, *nodes: dict[str, Any], **said: Any) -> Any:
    held = {"exit_code": 0, "stderr": "", "sbom": _sbom(*nodes) if nodes else None}
    return rs.diff.Outcome(**{**held, **said})


def _kinds(rs: SimpleNamespace, base: Any, head: Any) -> dict[str, bool]:
    return {one.kind: one.lost for one in rs.diff.differences("r", base, head)}


@pytest.mark.parametrize("raw", [None, b"no JSON", b"[]", b'{"@graph": 1}'])
def test_what_is_no_graph_has_no_facts(rs: SimpleNamespace, raw: bytes | None) -> None:
    assert rs.read.read_facts(raw) == {}


def test_both_forms_of_an_entry_are_one_fact(rs: SimpleNamespace) -> None:
    """The keys of 0.25.2 are read as today's, in statement and comment;
    the keys of an entry are of its form, so are apart."""
    old = _facts(
        rs,
        _package(comment="Metadata provenance: authors: Source: a.toml | Field: b"),
        _said("fields", fields={"authors": {"source": "a.toml"}}),
    )
    new = _facts(
        rs,
        _package(comment="Metadata provenance/1: author: Source: a.toml | Kind: m"),
        _now("fields", field={"author": {"source": "a.toml", "kind": "m"}}),
    )
    forms = ("claim ", "entry ", "statement ")
    assert {k: v for k, v in old.items() if not k.startswith(forms)} == {
        k: v for k, v in new.items() if not k.startswith(forms)
    }
    assert old["provenance Package demo author"] == ["a.toml"]
    assert old["comment-line Package demo author"] == ["a.toml"]


def test_a_statement_of_todays_form_is_a_change(rs: SimpleNamespace) -> None:
    """Both forms have the marker number 1: the host tells them apart."""
    base, head = (_outcome(rs, _package(), make("conflict")) for make in (_said, _now))
    assert "statement Package conflict changed" in _kinds(rs, base, head)
    assert not _kinds(rs, head, head)


def test_each_part_is_read(rs: SimpleNamespace) -> None:
    hashes = {"type": "Hash", "algorithm": "sha256", "hashValue": "ab"}
    agrees = [{"source": "g", "container": "w"}, {"source": "h"}]
    entry = {"source": "f", "container": "w", "agrees": agrees}
    fields: dict[str, Any] = {
        "field": {"x": [entry, {"value": "1"}], "y": "s"},
        "stand_in": {"name": {"source": "tool"}},
        "source_outcome": [{"outcome": "failed"}],
    }
    lines = (
        "Free text\nSource outcome/1: Outcome: failed\nMetadata provenance: n: Note: z"
    )
    metadata: dict[str, Any] = {
        "properties": {"valueTypes": 1, "hf.a": 2},
        "labels": ["a"],
    }
    facts = _facts(
        rs,
        {"type": "CreationInfo", "@id": "_:c"},
        {"type": "SpdxDocument", "spdxId": ID, "name": "n", "element": ["e"]},
        {"type": "Core_Thing", "spdxId": f"{ID}#T"},
        _package(verifiedUsing=[hashes], software_flag=True, comment=lines),
        _package(at="P-2"),
        _said("fields", **fields),
        _said("run", asked={"a": 1}),
        _said("conflict", field="authors", candidate=[{"value": "b"}, {"value": "a"}]),
        _said("enrichment", changes=[{"field": "licenses:x", "after": "MIT"}]),
        _said("enrichment", field={"base_model.1": {"value": "m"}}),
        _said("artifact-metadata", **metadata),
        {**_said("run"), "statement": "free words"},
        _edge("contains", [f"{ID}#P-2", f"{ID}#T"], comment="why", scope="runtime"),
        _said("fields", at="R-1", field={"z": {"source": "s"}}),
        _said("fields", at="nowhere", field={"z": {"source": "s"}}),
    )
    demo, edge = "Package demo", "<Package demo> contains <Package demo #2>"
    assert facts["property SpdxDocument name"] == ["n"]
    assert facts[f"property {demo} verifiedUsing[sha256]"] == ["ab"]
    assert facts[f"property {demo} software_flag"] == ["true"]
    assert facts[f"property {demo} comment"] == ["Free text"]
    assert facts[f"outcome {demo} "] == [
        "Source outcome/1: Outcome: failed",
        '{"outcome": "failed"}',
    ]
    assert facts[f"comment-line {demo} n"] == ["Note: z"]
    assert facts[f"provenance {demo} x"] == [
        "(no source)",
        "f in w",
        "g in w",
        "h",
    ]
    assert facts[f"provenance {demo} y"] == ["s"]
    assert facts[f"stand-in {demo} name"] == ["tool"]
    assert facts[f"conflict {demo} author"] == ["a", "b"]
    assert facts[f"enrichment {demo} licenses"] == ["MIT"]
    assert facts[f"enrichment {demo} base_model"] == ["m"]
    assert facts[f"metadata {demo} properties.value_type"] == ["1"]
    assert facts[f"metadata {demo} label"] == ['["a"]']
    assert facts[f"statement-key {demo} run.asked"] == ['{"a": 1}']
    assert facts[f"property {demo} annotation"] == ["free words"]
    assert facts[f"relationship {edge} "] == ["Relationship"]
    assert facts[f"property {edge} comment"] == ["why"]
    assert facts[f"property {edge} scope"] == ["runtime"]
    assert facts[f"relationship <{demo}> contains <Thing> "] == ["Relationship"]
    assert any(key.startswith(f"provenance <{demo}> contains") for key in facts)
    assert any(key.startswith("provenance None None ?") for key in facts)


def test_an_id_made_at_random_is_no_difference(rs: SimpleNamespace) -> None:
    """A version 4 UUID is masked; one made from a name (5) is told."""

    def ids(version: int, first: str) -> list[str]:
        node = _package()
        node["spdxId"] = f"{ID}-{first}9ac3a87-8ce4-{version}139-8a7e-37f5908c112b#P"
        held = rs.read.read_facts(_sbom(node))
        return [one for fact, v in held.items() if fact.part == "ids" for one in v]

    assert ids(4, "a") == ids(4, "b")
    assert ids(5, "a") != ids(5, "b")


def test_the_kinds_name_nothing_of_the_input(rs: SimpleNamespace) -> None:
    base = _outcome(
        rs,
        _package(software_homePage="a", software_downloadLocation="u"),
        _said("fields", fields={"hyperparameters.lr": {"source": "f"}}),
    )
    head = _outcome(
        rs,
        _package(software_homePage="b", software_packageVersion="1"),
        _package("other", "P-2", software_homePage="c"),
        _edge("dependsOn", [f"{ID}#P-2"], comment="why"),
    )
    assert _kinds(rs, base, head) == {
        "element Package added": False,
        "ids Annotation gone": False,
        "property Package software_downloadLocation gone": True,
        "property Package software_homePage changed": True,
        "property Package software_packageVersion added": False,
        "provenance Package hyperparameter.* gone": True,
        "relationship Package dependsOn Package added": False,
        "statement Package fields gone": True,
    }
    assert not _kinds(rs, base, base)


_HASH = {"type": "Hash", "algorithm": "sha256", "hashValue": "x"}
_TWO = [_package(), _package("two", "P-2")]


@pytest.mark.parametrize(
    ("base", "head", "kinds"),
    [
        (
            [_package(), _now("fields", field={"v": {"source": "f", key: "a"}})],
            [_package(), _now("fields", field={"v": {"source": "f", key: "b"}})],
            {f"claim Package v:{key} changed"},
        )
        for key in ("value", "basis", "rule")
    ]
    + [
        (
            [_package(), _said("fields", fields={"authors": {"rule": "a"}})],
            [_package(), _now("fields", legacy={"author": {"source": "f"}})],
            {"entry Package author:rule gone", "entry Package author:source added"}
            | {"provenance Package author changed", "statement Package fields changed"},
        ),
        (
            [_package(), _now("conflict", field="v", candidate=[{"value": "1"}])],
            [
                _package(),
                _now("conflict", field="v", candidate=[{"value": "1", "status": "s"}]),
            ],
            {"claim Package conflict v:status added"},
        ),
        (
            [_package(), _now("run", asked={"a": 1})],
            [_package(), _now("run", asked={"a": 2})],
            {"statement-key Package run.asked changed"},
        ),
        # A name of 0.25.2 come back in a statement of today is told.
        (
            [_package(), _said("fields", fields={"authors": {"source": "f"}})],
            [_package(), _said("fields", field={"authors": {"source": "f"}})],
            set(),
        ),
        (
            [_package(), _now("fields", field={"author": {"source": "f"}})],
            [_package(), _now("fields", field={"authors": {"source": "f"}})],
            {"provenance Package author gone", "provenance Package authors added"},
        ),
        (
            [*_TWO, _edge("other", [f"{ID}#P-2"])],
            [*_TWO, _edge("other", [f"{ID}#P-2"]), _edge("other", [f"{ID}#P-2"])],
            {"relationship Package other Package changed"},
        ),
        (
            [*_TWO, _edge("other", [f"{ID}#P-2"])],
            [*_TWO, _edge("other", f"{ID}#P-2", type="LifecycleScopedRelationship")],
            {"relationship Package other Package changed"},
        ),
        (
            [{"type": "CreationInfo", "@id": "_:c", "specVersion": "3.0.1"}],
            [{"type": "CreationInfo", "@id": "_:c", "specVersion": "3.1"}],
            {"property CreationInfo specVersion changed"},
        ),
        (
            [{"type": "SpdxDocument", "spdxId": ID, "element": [f"{ID}#P-1"]}, *_TWO],
            [{"type": "SpdxDocument", "spdxId": ID, "element": []}, *_TWO],
            {"unlisted SpdxDocument changed"},
        ),
        (
            [_package(verifiedUsing=[_HASH])],
            [_package(verifiedUsing=[{**_HASH, "type": "PackageVerificationCode"}])],
            {"property Package verifiedUsing[sha256]:type changed"},
        ),
        (
            [_package(verifiedUsing=[_HASH])],
            [_package(verifiedUsing=[_HASH, _HASH])],
            {"property Package verifiedUsing[sha256] changed"}
            | {"property Package verifiedUsing[sha256]:type changed"},
        ),
        (
            [_package()],
            [_package(comment="Metadata provenance: name: no source here")],
            {"property Package comment added"},
        ),
        # The older name in a comment line of today's form is told too.
        (
            [_package(comment="Metadata provenance/1: author: Source: f")],
            [_package(comment="Metadata provenance/1: authors: Source: f")],
            {"comment-line Package author gone", "comment-line Package authors added"},
        ),
        (
            [_package(), _now("fields", stand_in={"name": {"technique": "a"}})],
            [_package(), _now("fields", stand_in={"name": {"technique": "b"}})],
            {"claim Package name:technique changed"},
        ),
        # Said twice with one source: one entry.
        (
            [_package(), _now("fields", field={"v": {"source": "f"}})],
            [_package(), _now("fields", field={"v": [{"source": "f"}] * 2})],
            set(),
        ),
        (
            [_package(), {**_said("run"), "annotationType": "other"}],
            [_package(), {**_said("run"), "annotationType": "review"}],
            {"annotation annotationType changed"},
        ),
        (
            [_package(), {**_said("run"), "contentType": "a/b", "annotationType": "x"}],
            [_package(), {**_said("run"), "annotationType": "x"}],
            {"annotation contentType gone"},
        ),
        # No Annotation on one side: the statement tells it.
        (
            [_package()],
            [_package(), {**_said("run"), "contentType": "a/b"}],
            {"ids Annotation added", "statement Package run added"},
        ),
        (
            [_package(), _now("fields", field={"project_url.a": {"source": "f"}})],
            [_package(software_additionalPurpose=["x"])],
            {"provenance Package project_url.* gone", "statement Package fields gone"}
            | {"ids Annotation gone"}
            | {"property Package software_additionalPurpose added"},
        ),
        (
            [_package(), {**_said("run"), "statement": "a"}],
            [_package(), {**_said("run"), "statement": None}],
            {"property Package annotation changed"},
        ),
    ],
    ids=lambda value: "",
)
def test_a_change_beside_the_values_is_told(
    rs: SimpleNamespace, base: Any, head: Any, kinds: set[str]
) -> None:
    assert set(_kinds(rs, _outcome(rs, *base), _outcome(rs, *head))) == kinds


def test_the_context_is_read(rs: SimpleNamespace) -> None:
    one, two = (
        _outcome(rs, sbom=json.dumps({"@context": c, "@graph": []}).encode())
        for c in ("a", "b")
    )
    assert _kinds(rs, one, two) == {"context changed": True}


def test_a_time_of_change_is_no_difference(rs: SimpleNamespace) -> None:
    one, two = (_outcome(rs, stdout=f"PATH=a MODIFIED={n}\n") for n in "12")
    assert not _kinds(rs, one, two)


def test_output_and_crashes_are_kinds(rs: SimpleNamespace) -> None:
    crash = "Traceback (most recent call last):\n  x"
    base = _outcome(rs, stdout="PATH=a ROLE=- MODIFIED=1\nSAME=1\n", stderr=crash)
    head = _outcome(rs, stdout="PATH=a DESCRIBES=- MODIFIED=2\nSAME=1\nwords\n")
    assert set(_kinds(rs, base, head)) == {
        "message untagged Traceback (most recent call last): gone",
        "message usage text gone",
        "stdout PATH DESCRIBES MODIFIED added",
        "stdout PATH ROLE MODIFIED gone",
        "stdout text added",
        "traceback gone",
    }
    back = rs.diff.differences("r", head, base)
    assert "traceback added" in {one.kind for one in back}
    assert set(_kinds(rs, base, base)) == {"traceback both"}


def test_exit_status_sbom_and_messages_are_kinds(rs: SimpleNamespace) -> None:
    base = _outcome(
        rs,
        _package(),
        stderr="WARNING: FILE=a: x [over-cap]\nINFO: same\nWARNING: a [x-y]\n"
        "INFO: read 'a' from b/c\nINFO: M=1: p [q-r]\nINFO: M=2: p [q-r]",
    )
    head = _outcome(
        rs,
        exit_code=2,
        stderr="WARNING: FILE=a: y [over-cap]\nINFO: same\nusage: loom\n  [-h]\n"
        "odd\nINFO: M=1: s [q-r]",
    )
    assert _kinds(rs, base, head) == {
        "exit 0 -> 2": False,
        "message INFO [q-r] more or fewer": False,
        "message INFO read ~ from ~ gone": False,
        "message WARNING [over-cap] reworded": False,
        "message WARNING [x-y] gone": False,
        "message untagged odd added": False,
        "message usage text added": False,
        "sbom gone": True,
    }
    back = rs.diff.differences("r", head, base)
    assert [one.lost for one in back if one.kind == "sbom added"] == [False]
