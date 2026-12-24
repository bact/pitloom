# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A merged SBOM merged again: an element keeps one conflict record of a
field, whatever is merged and in whatever order.

See also: ``test_fragments_conflicts.py``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim.conflict import conflict_statement
from tests._candidates import candidate
from tests._license_graph import fragment_graph, write_fragment
from tests._merge_conflicts import (
    ELEMENT,
    Merged,
    annotation,
    claim_line,
    document,
    element,
    merge,
    shown,
)
from tests.assemble.embed_surfaces_shared import run_cli

pytestmark = pytest.mark.platform  # paths and files

_SELECTED, _PASSED = cm.SELECTED, cm.PASSED_OVER
_CLAIM = (
    "Source: a.toml | Kind: manifest | Location: version | Asserter: originator"
    " | Basis: declared"
)
_KEY = (ELEMENT, "version")


def _version(value: str, comment: str | None = None) -> list[dict[str, Any]]:
    fields = {"comment": comment} if comment else {}
    return [element(software_packageVersion=value, **fields)]


def _a() -> list[dict[str, Any]]:
    return _version("1", claim_line("version", _CLAIM))


def _first(tmp: Path) -> Merged:
    """``a.json`` (1, claimed) and ``b.json`` (2) in one document."""
    fragments = [("a.json", _a()), ("b.json", _version("2"))]
    return merge(tmp, document("first"), fragments, directory=True)


_ONE = ("1", "a.json", "a.toml", "originator")
_TWO = ("2", "b.json", "b.json", None)


def _said(merged: Merged) -> list[tuple[Any, ...]]:
    """Each candidate of the version's record but for its status, the
    selected one first."""
    record = merged.records[_KEY]
    chosen = [one for one in record.candidates if one.status == _SELECTED]
    assert chosen[0].claim.value == merged.elements[ELEMENT]["software_packageVersion"]
    return [(v, f, label, who) for v, _, f, label, who in shown(record)[1]]


@pytest.mark.parametrize(
    ("order", "kept"),
    [
        ("Mb", [_ONE, _TWO]),
        ("Ma", [_ONE, _TWO]),
        ("aM", [_ONE, _TWO]),
        ("bM", [_TWO, _ONE]),
        ("MM", [_ONE, _TWO]),
        ("M", [_ONE, _TWO]),
        ("abM", [_ONE, _TWO]),
        ("Mc", [_ONE, _TWO, ("3", "c/c.json", "c.json", None)]),
        ("cM", [("3", "c/c.json", "c.json", None), _ONE, _TWO]),
    ],
)
def test_a_merged_sbom_merged_again_has_one_record(
    tmp_path: Path, order: str, kept: list[tuple[Any, ...]]
) -> None:
    """A candidate keeps the name of the file it first came from, and its
    claim, over the merged SBOM that states the same value."""
    first = _first(tmp_path / "first")
    held: dict[str, Any] = {
        "M": first,
        "a": _a(),
        "b": _version("2"),
        "c": _version("3"),
    }
    names = {"M": "m", "a": "a", "b": "b", "c": "c/c"}
    fragments = [
        (f"{names[one]}{'-again' * order[:n].count(one)}.json", held[one])
        for n, one in enumerate(order)
    ]
    merged = merge(tmp_path / "again", document("second"), fragments, directory=True)
    assert _said(merged) == kept
    assert dict(merged.records[_KEY].rules) == {"version": cm.RULE_TIE_BREAK}
    if order in ("Mb", "Ma", "aM", "MM", "M", "abM"):
        assert merged.ids == first.ids  # nothing new: the very record
        assert merged.elements[merged.ids[0]] == {
            **first.elements[first.ids[0]],
            "creationInfo": merged.elements[merged.ids[0]]["creationInfo"],
        }
    else:
        assert not set(merged.ids) & set(first.ids)
    assert not [i for i in first.ids if i not in merged.ids and i in merged.text]


def test_loom_merge_of_its_own_output_adds_no_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The command, twice: the second directory holds the first's output and
    a file it was made from."""
    for turn, files in (
        ("1", {"a": _a(), "b": _version("2")}),
        ("2", {"b": _version("2")}),
    ):
        (tmp_path / turn).mkdir(exist_ok=True)
        for name, held in files.items():
            write_fragment(tmp_path / turn / f"{name}.json", fragment_graph(held))
    texts = []
    for turn, out in (("1", tmp_path / "2" / "a.json"), ("2", tmp_path / "out.json")):
        run_cli(["merge", str(tmp_path / turn), "-o", str(out)], monkeypatch)
        graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
        said = [e["statement"] for e in graph if e["type"] == "Annotation"]
        texts.append([text for text in said if cm.CONFLICT_SCHEMA in text])
    assert len(texts[0]) == 1 and texts[0] == texts[1]
    fragments = [one["fragment"] for one in json.loads(texts[0][0])["candidate"]]
    assert fragments == ["a.json", "b.json"]


def test_two_merged_sboms_of_one_field_make_one_record(tmp_path: Path) -> None:
    """Neither knows the other's values, and the record joins them; a
    merge of that adds nothing."""
    left = _first(tmp_path / "1")
    right = merge(
        tmp_path / "2",
        document("right"),
        [("b.json", _version("2")), ("c.json", _version("3"))],
        directory=True,
    )
    three = ("3", "c.json", "c.json", None)
    pair: list[tuple[str, Any]] = [("l.json", left), ("r.json", right)]
    joined = merge(tmp_path / "3", document("j"), pair, directory=True)
    assert _said(joined) == [_ONE, _TWO, three]
    turned = merge(tmp_path / "4", document("t"), pair[::-1], directory=True)
    assert sorted(_said(turned), key=str) == sorted([_ONE, _TWO, three], key=str)
    whole: list[tuple[str, Any]] = [*pair, ("j.json", joined)]
    again = merge(tmp_path / "5", document("again"), whole, directory=True)
    assert _said(again) == [_ONE, _TWO, three]


def test_the_document_s_own_value_takes_the_name_of_its_sbom(tmp_path: Path) -> None:
    """In the project's SBOM its own value names no fragment; merged with
    another, that SBOM is a fragment itself."""
    fragments = [("f.json", _version("2"))]
    project = merge(tmp_path / "1", document("p", _version("1")), fragments)
    assert shown(project.records[_KEY])[1][0] == ("1", _SELECTED, None, None, None)
    again: list[tuple[str, Any]] = [("p.json", project), ("g.json", _version("3"))]
    merged = merge(tmp_path / "2", document("q"), again)
    assert _said(merged) == [
        ("1", "p.json", "p.json", None),
        ("2", "f.json", "f.json", None),
        ("3", "g.json", "g.json", None),
    ]


def test_the_claim_of_the_document_s_own_value_is_kept(tmp_path: Path) -> None:
    project = merge(tmp_path / "1", document("p", _a()), [("f.json", _version("2"))])
    again: list[tuple[str, Any]] = [("p.json", project), ("g.json", _version("3"))]
    merged = merge(tmp_path / "2", document("q"), again)
    assert _said(merged)[0] == ("1", "p.json", "a.toml", "originator")


def test_a_record_with_no_value_selected_is_kept(tmp_path: Path) -> None:
    """The element keeps a placeholder: the record selects nothing, and
    again when merged again."""
    base = document("u", _version("UNKNOWN"))
    fragments = [("a.json", _a()), ("b.json", _version("2"))]
    first = merge(tmp_path / "1", base, fragments)
    again = merge(tmp_path / "2", document("again"), [("m.json", first)])
    assert again.records == first.records and again.ids == first.ids
    held: list[tuple[str, Any]] = [("m.json", first), ("n.json", first)]
    twice = merge(tmp_path / "3", document("twice"), held)
    assert twice.records == first.records
    # A placeholder that a later merge meets with a value states none.
    other: list[tuple[str, Any]] = [("m.json", first), ("c.json", _version("3"))]
    more = merge(tmp_path / "4", document("more"), other)
    values = [one.claim.value for one in more.records[_KEY].candidates]
    assert values == ["1", "2", "3"] and not more.records[_KEY].rules


def _built(value: str) -> str:
    """A record a build made: two sources of one project, no fragment."""
    source = cm.SourceRef(label="setup.cfg", kind=cm.KIND_MANIFEST)
    facets: dict[str, Any] = {
        "asserter": cm.ORIGINATOR,
        "basis": cm.DECLARED,
        "source": source,
    }
    record = cm.ConflictRecord(
        field="version",
        candidates=(
            candidate("version", _SELECTED, value=value, slot="version", **facets),
            candidate("version", _PASSED, value="0", **facets),
        ),
        rules=(("version", cm.RULE_SOURCE_ORDER),),
    )
    return canonical_json(conflict_statement(record))


def test_a_record_a_build_made_is_never_read_or_changed(tmp_path: Path) -> None:
    """It is the record of its own run: the merge's stands beside it."""
    statement = _built("1")
    fragments = [
        ("a.json", [*_version("1"), annotation(statement)]),
        ("b.json", _version("2")),
    ]
    merged = merge(tmp_path, document("main"), fragments)
    assert statement in merged.statements and len(merged.statements) == 2
    assert [one.claim.value for one in merged.records[_KEY].candidates] == ["1", "2"]


@pytest.mark.parametrize(
    "broken",
    [
        '{"kind":"conflict","schema":"' + cm.CONFLICT_SCHEMA,
        canonical_json({"kind": "conflict", "schema": cm.CONFLICT_SCHEMA}),
        f'"{cm.CONFLICT_SCHEMA}"',
        "[" * 100_000 + cm.CONFLICT_SCHEMA,
    ],
    ids=["no-json", "no-record", "text", "deep"],
)
def test_a_record_that_cannot_be_read_is_left_alone(
    tmp_path: Path, broken: str
) -> None:
    base = document("main", [*_version("1"), annotation(broken)])
    merged = merge(tmp_path, base, [("b.json", _version("2"))])
    assert broken in merged.statements and len(merged.statements) == 2
    assert _KEY in merged.records


@pytest.mark.parametrize("merged_first", [True, False])
def test_a_masked_value_is_the_one_it_masks(tmp_path: Path, merged_first: bool) -> None:
    """The first SBOM states each URL masked: merged with a file it was made
    from, which has the credential, it learns no new value."""

    def at(url: str) -> list[dict[str, Any]]:
        return [element(software_downloadLocation=url)]

    secret = at("https://bob:hunter2secret@h.example/a.tgz")
    files = [("a.json", secret), ("b.json", at("https://h.example/b.tgz"))]
    first = merge(tmp_path / "1", document("one"), files)
    assert "hunter2secret" not in first.text
    values = [
        one.claim.value
        for one in first.records[ELEMENT, "download_location"].candidates
    ]
    assert values[0] == first.elements[ELEMENT]["software_downloadLocation"]
    again: list[tuple[str, Any]] = [("m.json", first), files[0]]
    merged = merge(
        tmp_path / "2", document("two"), again if merged_first else again[::-1]
    )
    assert "hunter2secret" not in merged.text
    assert merged.records == first.records
    # The element's own credential is masked by a record that states it.
    assert (merged.ids == first.ids) is merged_first


def test_two_values_that_differ_in_a_credential_are_two(tmp_path: Path) -> None:
    base = document("m")
    fragments = [
        (
            f"{user}.json",
            [element(software_downloadLocation=f"https://{user}:hunter2@h.example/a")],
        )
        for user in ("alice", "bob")
    ]
    merged = merge(tmp_path, base, fragments)
    assert "hunter2" not in merged.text
    record = merged.records[ELEMENT, "download_location"]
    assert [one.fragment for one in record.candidates] == ["alice.json", "bob.json"]
