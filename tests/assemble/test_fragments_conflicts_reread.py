# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A record read back in a later merge: whose claim a value has, what a mask
hides, the id an element has now, and the time all of it takes.

See also: ``test_fragments_conflicts_again.py`` (merging again) and
``test_fragments_conflicts_settled.py``.
"""

from __future__ import annotations

import json
from itertools import count
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_candidates import Candidates
from pitloom.assemble.spdx3._fragments_equal import json_key
from pitloom.assemble.spdx3._fragments_ids import mint_extra_id
from pitloom.assemble.spdx3._fragments_renamed import RenamedIds
from pitloom.assemble.spdx3._fragments_stated import Stated, candidate_of, value_of
from pitloom.core import claim as cm
from pitloom.core.claim._vocab_outcome import NO_CLAIM_NEAR_MISS as NEAR_MISS
from pitloom.core.claim.conflict import parse_conflict_statement
from tests._candidates import candidate
from tests._merge_conflicts import (
    ELEMENT,
    Merged,
    annotation,
    claims_statement,
    document,
    element,
    merge,
    shown,
)

pytestmark = pytest.mark.platform  # paths and files

_KEY = (ELEMENT, "version")
_FIRST = "https://u:secretpw1@h.example/a"
_SECOND = "https://u:otherpw22@h.example/a"
_MASKED = "https://***:***@h.example/a"

_Fragments = list[tuple[str, Any]]


def _version(value: str) -> list[dict[str, Any]]:
    return [element(software_packageVersion=value)]


def _values(merged: Merged, field: str = "version") -> list[tuple[Any, ...]]:
    """Value, status and fragment of each candidate."""
    return [one[:3] for one in shown(merged.records[ELEMENT, field])[1]]


def test_a_claim_with_no_value_is_not_of_the_value_it_was_passed_over_for(
    tmp_path: Path,
) -> None:
    """The merged SBOM holds the claim of 1.0 beside the value 2.0, which no
    one claims: the record says so, and a later merge keeps to it."""
    note = {
        "asserter": "originator",
        "basis": "declared",
        "kind": "manifest",
        "source": "pyproject.toml",
    }
    claimed = [*_version("1.0"), annotation(claims_statement(version=note))]
    first = merge(
        tmp_path / "1",
        document("f"),
        [("a.json", _version("2.0")), ("b.json", claimed)],
        directory=True,
    )
    fragments: _Fragments = [("m.json", first), ("n.json", _version("3.0"))]
    want = [
        ("2.0", cm.SELECTED, "a.json", "a.json", None),
        ("1.0", cm.PASSED_OVER, "b.json", "pyproject.toml", "originator"),
        ("3.0", cm.PASSED_OVER, "n.json", "n.json", None),
    ]
    for turned in (fragments, fragments[::-1]):
        merged = merge(tmp_path / "2", document("s"), turned, directory=True)
        found = shown(merged.records[_KEY])[1]
        assert sorted(o[0] for o in found) == ["1.0", "2.0", "3.0"]
        assert {o[0]: o[2:] for o in found} == {o[0]: o[2:] for o in want}
    # And as the document merged into.
    base = document("b", list(_plain(first)))
    merged = merge(tmp_path / "3", base, [("n.json", _version("3.0"))])
    assert shown(merged.records[_KEY])[1] == want


def _plain(merged: Merged) -> list[dict[str, Any]]:
    """The package of *merged* and what is said of it."""
    held = merged.elements.values()
    return [
        {k: v for k, v in one.items() if k != "creationInfo"}
        for one in held
        if one["type"] in ("software_Package", "Annotation")
    ]


@pytest.mark.parametrize("names", ["am", "ma", "abm", "mab", "bma", "zm", "zym"])
def test_a_credential_an_earlier_merge_masked_stays_masked(
    tmp_path: Path, names: str
) -> None:
    """Two URLs that differ in the credential alone are two values, also when
    the record held has them alike; a file may have another name now."""
    raw = {"a": _FIRST, "b": _SECOND, "z": _FIRST, "y": _SECOND}
    stated = {
        name: [element(software_packageVersion=url, description=f"see {url}")]
        for name, url in raw.items()
    }
    files: _Fragments = [(f"{name}.json", held) for name, held in stated.items()]
    first = merge(tmp_path / "1", document("f"), files[:2], directory=True)
    assert [o[0] for o in _values(first)] == [_MASKED, _MASKED]
    held: dict[str, Any] = {**stated, "m": first}
    fragments = [(f"{name}.json", held[name]) for name in names]
    merged = merge(tmp_path / "2", document("s"), fragments, directory=True)
    assert "secretpw1" not in merged.text and "otherpw22" not in merged.text
    assert merged.elements[ELEMENT]["software_packageVersion"] == _MASKED
    found = _values(merged)
    assert [o[0] for o in found] == [_MASKED, _MASKED]
    assert {o[2] for o in found} == {"a.json", "b.json"}


def test_values_of_one_file_that_differ_in_a_credential_are_one_as_written(
    tmp_path: Path,
) -> None:
    """The record could not tell them apart, and would say one thing twice."""

    def model(*values: str) -> list[dict[str, Any]]:
        entries = [{"type": "DictionaryEntry", "key": "k", "value": v} for v in values]
        return [element("ai_AIPackage", ai_hyperparameter=entries)]

    files = [("a.json", model("x")), ("b.json", model(_FIRST, _SECOND))]
    merged = merge(tmp_path, document("m"), files)
    assert _values(merged, "hyperparameter.k") == [
        ("x", cm.SELECTED, "a.json"),
        (_MASKED, cm.PASSED_OVER, "b.json"),
    ]


@pytest.mark.parametrize("stands", [0, 1])
def test_of_two_alike_as_written_the_one_that_stands_stays(stands: int) -> None:
    candidates = Candidates("version", {})
    for value in (_FIRST, _SECOND, "x"):
        candidates.add(candidate("version", cm.PASSED_OVER, value=value))
    found = candidates.record(stands, ties=False).candidates
    assert [(o.claim.value, o.status) for o in found] == [
        ((_FIRST, _SECOND)[stands], cm.SELECTED),
        ("x", cm.PASSED_OVER),
    ]


def test_alike_values_of_two_records_are_joined_by_their_file() -> None:
    """The first record knows one of them, whatever the order of the second."""

    def of(name: str) -> cm.Candidate:
        return candidate(
            "version", cm.PASSED_OVER, value=_MASKED, fragment=f"{name}.json"
        )

    candidates = Candidates("version", {})
    candidates.add_record([of("a")])
    candidates.add_record([of("c"), of("a")])
    assert [one.fragment for one in candidates.found] == ["a.json", "c.json"]
    # The file of the credential, not the first of the mask; then the mask's.
    named = candidate("version", cm.PASSED_OVER, value=_SECOND, fragment="c.json")
    assert candidates.add(named) == 1
    assert candidates.standing(_MASKED, 1, None) == 1


@pytest.mark.parametrize("word", ["UNKNOWN", "NOASSERTION", " unknown", "N/A"])
@pytest.mark.parametrize("turned", [False, True])
def test_a_dataset_s_placeholder_is_no_candidate(
    tmp_path: Path, word: str, turned: bool
) -> None:
    """Its readers take each of these words for no information."""

    def data(text: str) -> list[dict[str, Any]]:
        kind = "dataset_DatasetPackage"
        return [element(kind, dataset_datasetType=["text"], dataset_intendedUse=text)]

    files = [("a.json", data(word)), ("b.json", data("x"))]
    merged = merge(tmp_path, document("m"), files[::-1] if turned else files)
    assert not merged.records


def test_a_word_that_asserts_nothing_is_no_candidate(tmp_path: Path) -> None:
    files = [
        (f"{word}.json", [element("ai_AIPackage", ai_autonomyType=word)])
        for word in ("noAssertion", "yes")
    ]
    assert not merge(tmp_path, document("m"), files).records


def _supplied(name: str, label: str) -> list[dict[str, Any]]:
    """The element with the supplier *label*, of an id of *name*."""
    org = f"https://{name}.example/d#Org"
    held = {"type": "Organization", "spdxId": org, "name": label}
    return [held, element(suppliedBy=org)]


@pytest.mark.parametrize("also", [(), ("a.json", "b.json")], ids=["m", "m-and-files"])
def test_a_record_names_an_element_by_the_id_it_has_now(
    tmp_path: Path, also: tuple[str, ...]
) -> None:
    """The supplier of ``a`` folds into the one of ``0``, of the same name."""
    files = {"a.json": _supplied("a", "A"), "b.json": _supplied("b", "B")}
    first = merge(tmp_path / "1", document("f"), files.items(), directory=True)
    assert _values(first, "supplied_by")[0][0] == "https://a.example/d#Org"
    fragments: _Fragments = [
        ("0.json", _supplied("0", "A")[:1]),
        ("m.json", first),
        *((name, files[name]) for name in also),
    ]
    merged = merge(tmp_path / "2", document("s"), fragments, directory=True)
    assert merged.elements[ELEMENT]["suppliedBy"] == "https://0.example/d#Org"
    assert _values(merged, "supplied_by") == [
        ("https://0.example/d#Org", cm.SELECTED, "a.json"),
        ("https://b.example/d#Org", cm.PASSED_OVER, "b.json"),
    ]


def test_the_id_of_an_element_now() -> None:
    ids = RenamedIds()
    ids.folded["f"] = {"a": "b"}
    assert [ids.now("a"), ids.now("a", "g"), ids.now("a", "f")] == ["a", "a", "b"]
    ids.promoted("b", "c")
    ids.promoted("c", "b")
    ids.promoted("b", "d")
    assert [ids.now("a", "f"), ids.now("b"), ids.now("c")] == ["d", "d", "d"]
    ids.promoted("x", "y")
    ids.promoted("y", "x")  # back to its own: no endless walk
    assert [ids.now("x"), ids.now("y")] == ["x", "x"]


@pytest.mark.parametrize("field", ["_id", "creation_info"])
def test_a_record_of_what_no_fold_merges_stays(tmp_path: Path, field: str) -> None:
    """A forged one: it gains no candidate."""
    files = [("a.json", _version("1")), ("b.json", _version("2"))]
    first = merge(tmp_path / "1", document("f"), files)
    text = first.text.replace('version\\"', f'{field}\\"')
    assert text != first.text
    fragments: _Fragments = [
        ("c.json", _version("1")),
        ("m.json", first._replace(text=text)),
    ]
    merged = merge(tmp_path / "2", document("s"), fragments)
    assert merged.ids == first.ids
    assert _values(merged, field) == _values(first)


@pytest.mark.parametrize("held", [False, True])
def test_each_value_is_read_a_fixed_number_of_times(held: bool) -> None:
    """Not once for each other value: a file may state thousands."""
    number = 50
    texts = [json.dumps({"a": n}) for n in range(number)]
    values = [candidate("version", cm.PASSED_OVER, value=t) for t in texts]
    candidates = Candidates("version", {})
    with patch(
        "pitloom.assemble.spdx3._fragments_candidates.json_key", side_effect=json_key
    ) as reads:
        if held:
            candidates.add_record(values)
        else:
            for one in values:
                candidates.add(one)
        candidates.standing(texts[-1], None, None)
    assert len(candidates.found) == number
    assert reads.call_count <= 4 * number


def test_ids_are_minted_in_one_count() -> None:
    asked: list[str] = []

    class _Taken(set[str]):
        def __contains__(self, item: object) -> bool:
            asked.append(str(item))
            return super().__contains__(item)

    taken, numbers = _Taken({"n#p-2"}), count(1)
    for _ in range(3):
        taken.add(mint_extra_id("n", "p", taken, numbers=numbers))
    assert asked == ["n#p-1", "n#p-2", "n#p-3", "n#p-4"]
    assert mint_extra_id("n", "p", taken) == "n#p-5"


def test_a_record_names_an_element_given_another_id(tmp_path: Path) -> None:
    """Two later files share the id of the file by its hash, so the document's
    takes it."""

    def file(spdx_id: str, digest: str) -> dict[str, Any]:
        held = {"type": "Hash", "algorithm": "sha256", "hashValue": digest * 64}
        name = spdx_id.rpartition("#")[2]
        return {
            "type": "software_File",
            "spdxId": spdx_id,
            "name": name,
            "verifiedUsing": [held],
        }

    def edge(source: str) -> dict[str, Any]:
        return {
            "type": "Relationship",
            "spdxId": f"{ELEMENT}-R",
            "relationshipType": "contains",
            "from": source,
            "to": [ELEMENT],
        }

    one, two = "https://a.example/d#One", "https://b.example/d#Two"
    pinned = "https://pinned.example/d#One"
    files: _Fragments = [
        ("a.json", [element(), file(one, "a"), edge(one)]),
        ("b.json", [element(), file(two, "b"), edge(two)]),
    ]
    first = merge(tmp_path / "1", document("f"), files, directory=True)
    fragments: _Fragments = [
        ("m.json", first),
        ("p.json", [file(pinned, "a")]),
        ("q.json", [file(pinned, "a")]),
    ]
    merged = merge(tmp_path / "2", document("s"), fragments, directory=True)
    assert merged.elements[f"{ELEMENT}-R"]["from"] == pinned
    found = shown(merged.records[f"{ELEMENT}-R", "from"])[1]
    assert [o[:2] for o in found] == [(pinned, cm.SELECTED), (two, cm.PASSED_OVER)]


@pytest.mark.parametrize("turned", [False, True])
def test_a_candidate_states_the_credential_for_it_to_be_masked(turned: bool) -> None:
    """Of the raw value and its mask, whichever comes first or says more."""
    raw = candidate("version", cm.PASSED_OVER, value=_FIRST, fragment="a.json")
    claimed = candidate("version", cm.PASSED_OVER, value=_MASKED, asserter="originator")
    candidates = Candidates("version", {})
    for one in (claimed, raw) if turned else (raw, claimed):
        candidates.add(one)
    assert len(candidates.found) == 1
    found = candidates.found[0]
    assert (found.claim.value, found.claim.asserter) == (_FIRST, "originator")


def test_a_document_s_record_goes_before_its_claims(tmp_path: Path) -> None:
    """Of two alike as written the selected one is the element's; of a value
    the record has not, no claim is known to be."""
    files = [("a.json", _version(_FIRST)), ("b.json", _version(_SECOND))]
    first = merge(tmp_path, document("f"), files, directory=True)
    (statement,) = first.statements
    data = json.loads(statement)
    data["candidate"].reverse()  # as another tool may order them
    note = {"asserter": "originator", "basis": "declared", "kind": "manifest"}
    claimed = claims_statement(version={**note, "source": "p.toml"})
    objects = document(
        "s", [*_version("x"), annotation(json.dumps(data)), annotation(claimed, "N2")]
    ).object_set.objects
    notes = tuple(o for o in objects if isinstance(o, spdx3.Annotation))
    stated = Stated("m.json", None, notes)
    own = candidate_of(stated, "version", _MASKED)
    assert own is not None and own.fragment == "a.json"
    other = candidate_of(stated, "version", "x")
    assert other is not None and other.claim.asserter is None
    assert other.fragment == "m.json"


def test_a_word_that_is_a_placeholder_of_a_dataset_alone(tmp_path: Path) -> None:
    files = [("a.json", _version("N/A")), ("b.json", _version("unknown"))]
    merged = merge(tmp_path, document("m"), files)
    assert [o[0] for o in _values(merged)] == ["N/A", "unknown"]


def test_many_names_of_one_file_are_told_apart_by_their_paths() -> None:
    """Each is compared once, not with every other of the same last part."""
    candidates = Candidates("name", {})
    values = [f"a{n}/f" for n in range(50)]
    with patch(
        "pitloom.assemble.spdx3._fragments_candidates._paths_suffix_match"
    ) as compared:
        for value in values:
            candidates.add(candidate("name", cm.PASSED_OVER, value=value))
    assert len(candidates.found) == 50 and not compared.called
    found = [
        candidates.add(candidate("name", cm.PASSED_OVER, value=value))
        for value in ("x/a7/f", "f", "7/f", "a7/f/")
    ]
    assert found == [7, 0, 50, 51]


@pytest.mark.parametrize(
    "why",
    [
        {"eligibility_rule": "not-comparable"},
        {
            "asserter": "originator",
            "basis": "declared",
            "reason": NEAR_MISS,
            "reason_class": "inconclusive",
        },
    ],
    ids=["rule", "reason"],
)
def test_a_candidate_once_passed_over_can_be_selected(
    tmp_path: Path, why: dict[str, str]
) -> None:
    """Another tool's record may say why: the file that states the credential
    comes first now, and it stays masked."""
    passed = {"fragment": "a.json", "kind": "fragment", "source": "a.json"}
    chosen = {"fragment": "b.json", "kind": "fragment", "source": "b.json"}
    statement = {
        "candidate": [
            {**chosen, "slot": "version", "status": "selected", "value": "1"},
            {**passed, **why, "status": "passed-over", "value": _MASKED},
        ],
        "field": "version",
        "kind": "conflict",
        "rule": {"version": "tie-break"},
        "schema": cm.CONFLICT_SCHEMA,
    }
    record = parse_conflict_statement(statement).usable_record
    assert record is not None  # it breaks no rule as it is
    held = [*_version(_MASKED), annotation(json.dumps(statement))]
    fragments: _Fragments = [("c.json", _version(_FIRST)), ("m.json", held)]
    merged = merge(tmp_path, document("s"), fragments, directory=True)
    assert "secretpw1" not in merged.text
    assert _values(merged) == [
        (_MASKED, cm.SELECTED, "a.json"),
        ("1", cm.PASSED_OVER, "b.json"),
    ]


def test_a_truth_value_is_written_as_json() -> None:
    assert [value_of(value) for value in (True, False)] == ["true", "false"]


def test_one_json_in_the_element_s_spelling_keeps_its_file(tmp_path: Path) -> None:
    """Its file states the same value: only the text differs."""
    one, other = '{"a":1,"b":2}', '{"b": 2, "a": 1}'
    files = [("a.json", _version(one)), ("b.json", _version("x"))]
    first = merge(tmp_path / "1", document("f"), files)
    base = document("s", _version(other))
    merged = merge(tmp_path / "2", base, [("m.json", first)])
    assert _values(merged) == [
        (other, cm.SELECTED, "a.json"),
        ("x", cm.PASSED_OVER, "b.json"),
    ]
