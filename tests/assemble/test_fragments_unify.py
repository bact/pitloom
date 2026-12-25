# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Direct unit tests for the low-level merge helpers in
:mod:`pitloom.assemble.spdx3._fragments_unify` and `_fragments_props`, covering
branches not reached by the higher-level `merge_fragments()` integration tests in
:mod:`tests.core.test_fragments_misc`.
"""

# pylint: disable=protected-access

from __future__ import annotations

import itertools
import json
import logging
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom
from pitloom.assemble.spdx3 import _fragments_hash_index as hash_index
from pitloom.assemble.spdx3 import _fragments_props as props
from pitloom.assemble.spdx3 import _fragments_rewrite as rewrite
from pitloom.assemble.spdx3 import _fragments_unify as unify
from pitloom.assemble.spdx3._fragments_hashes import digests_of
from pitloom.export.spdx3_json import Spdx3JsonExporter, sha256_hash
from tests._license_graph import fragment_graph, write_fragment

_CLAIM = "Source: README.md | Kind: card"


def test_merge_index_unifies_hashes_differing_only_in_case() -> None:
    upper, lower = "AB" * 32, "ab" * 32
    assert upper != lower
    exporter = Spdx3JsonExporter()
    first = spdx3.software_File(name="a.py")
    first.verifiedUsing = [sha256_hash(lower)]
    exporter.object_set.add(first)
    second = spdx3.software_File(name="a.py")
    # Built directly: sha256_hash() would lowercase it.
    raw = spdx3.Hash(algorithm=spdx3.HashAlgorithm.sha256, hashValue=upper)
    second.verifiedUsing = [raw]
    assert raw.hashValue == upper
    assert unify._MergeIndex(exporter).hashes.find(second) is first


def test_normalize_value_plain_list() -> None:
    assert props._normalize_value([1, 2]) == (2, ((3, "int", 1), (3, "int", 2)))


def test_is_empty_false_for_non_empty_scalar() -> None:
    assert props._is_empty(5) is False


def test_paths_suffix_match_rejects_non_string_inputs() -> None:
    assert props._paths_suffix_match(1, "a/b.py") is False
    assert props._paths_suffix_match("a/b.py", 1) is False


def test_merge_scalar_sets_when_canonical_empty() -> None:
    canonical = spdx3.Agent(name="Pitloom")
    props._merge_scalar(canonical, "comment", None, "from duplicate")
    assert canonical.comment == "from duplicate"


def test_merge_scalar_warns_on_real_conflict(
    caplog: pytest.LogCaptureFixture,
) -> None:
    canonical = spdx3.software_File(name="a.py", spdxId="urn:t#File-1")
    with caplog.at_level(logging.WARNING, logger="pitloom.assemble.spdx3.fragments"):
        props._merge_scalar(canonical, "name", "a.py", "b.py")
    assert [r.message for r in caplog.records] == [
        "Merge: ELEMENT=urn:t#File-1: name differs; kept 'a.py', dropped 'b.py'"
    ]
    assert [getattr(r, "pitloom_code", None) for r in caplog.records] == [
        "fragment-conflict"
    ]


def test_merge_comment_sets_when_canonical_empty() -> None:
    canonical = spdx3.Agent(name="Pitloom")
    props._merge_comment(canonical, None, "hello")
    assert canonical.comment == "hello"


@pytest.mark.parametrize(
    ("first", "second", "merged"),
    [
        ("first", "second", "first; second"),
        ("a", "a; b", "a; b"),
        ("a; b", "a", "a; b"),
        ("x; y", "y; x", "x; y"),
        ("y; x", "x; y", "y; x"),
        # A part a newline joins is a part too.
        ("a\nb", "b", "a\nb"),
        ("b", "a\nb", "b; a"),
        # Two new parts side by side keep the separator between them.
        ("a", "b\nc", "a; b\nc"),
        # A held part between two new ones: the later gets its own.
        ("a", "b; a\nc", "a; b; c"),
        ("a", "b; b", "a; b"),
        # A claim string stays on a line of its own, from either side.
        (_CLAIM, "plain", f"{_CLAIM}\nplain"),
        ("plain", _CLAIM, f"plain\n{_CLAIM}"),
        (f"a\n{_CLAIM}", "b", f"a\n{_CLAIM}\nb"),
        # A third party's "Source: " text is no claim.
        ("Source: x | mirror", "b", "Source: x | mirror; b"),
    ],
    ids=[
        "two",
        "part-then-whole",
        "whole-then-part",
        "swapped",
        "swapped-back",
        "newline-part-held",
        "newline-part-new",
        "adjacent-kept",
        "gap",
        "repeated",
        "claim-first",
        "claim-second",
        "claim-last-line",
        "not-a-claim",
    ],
)
def test_merge_comment_appends_only_the_parts_it_lacks(
    first: str, second: str, merged: str
) -> None:
    canonical = spdx3.Agent(name="Pitloom")
    props._merge_comment(canonical, first, second)
    assert canonical.comment == merged


_Q, _A = "derivation: quantized", "derivation: adapter"
_BOTH = "derivation: adapter, quantized"
# A claim whose note is no part of the relationship's words.
_NOTED = f"{_CLAIM} | Note: seen; derivation: merge"


@pytest.mark.parametrize(
    ("comments", "merged"),
    [
        ((_NOTED, _Q, _A), f"{_NOTED}\n{_BOTH}"),
        ((_Q, _NOTED, _A), f"{_BOTH}\n{_NOTED}"),
        ((_Q, _A, _NOTED), f"{_BOTH}\n{_NOTED}"),
        # The break after a claim outlives the part folded away behind it.
        ((_Q, _NOTED, f"{_A}; plain"), f"{_BOTH}\n{_NOTED}\nplain"),
    ],
    ids=["claim-first", "claim-middle", "claim-last", "text-after"],
)
def test_derivations_fold_around_a_claim_string_and_stay_folded(
    comments: tuple[str, str, str], merged: str
) -> None:
    relationship = spdx3.Relationship()
    for comment in comments:
        props._merge_comment(relationship, relationship.comment, comment)
    assert relationship.comment == merged
    for comment in (*comments, merged):
        props._merge_comment(relationship, relationship.comment, comment)
        assert relationship.comment == merged


_NO_ASSERTION = str(spdx3.RelationshipCompleteness.noAssertion)


@pytest.mark.parametrize(
    "value",
    [None, "", str(spdx3.RelationshipCompleteness.complete), _NO_ASSERTION],
    ids=["none", "empty", "complete", "no-assertion"],
)
def test_only_the_no_assertion_completeness_is_a_placeholder(value: str | None) -> None:
    assert props.is_no_assertion(value) is (value == _NO_ASSERTION)


def _agent(spdx_id: str = "urn:agent-1") -> spdx3.Agent:
    agent = spdx3.Agent(name="A1")
    agent.spdxId = spdx_id
    return agent


def _sha256(value: str = "ab") -> spdx3.Hash:
    return spdx3.Hash(algorithm=spdx3.HashAlgorithm.sha256, hashValue=value)


@pytest.mark.parametrize(
    ("prop", "existing", "duplicate", "added"),
    [
        ("originatedBy", _agent, _agent, False),
        ("originatedBy", lambda: "urn:agent-1", _agent, False),
        ("originatedBy", _agent, lambda: "urn:agent-1", False),
        ("originatedBy", _agent, lambda: _agent("urn:agent-2"), True),
        ("verifiedUsing", _sha256, _sha256, False),
        ("verifiedUsing", _sha256, lambda: _sha256("cd"), True),
    ],
    ids=["object", "id-then-object", "object-then-id", "other", "hash", "hash-new"],
)
def test_merge_list_keys_an_element_by_id_and_a_hash_by_content(
    prop: str, existing: Any, duplicate: Any, added: bool
) -> None:
    """An element reference is present whether held as the object or its id;
    an object with no id (a ``Hash``) is present when equal in content."""
    canonical = spdx3.software_Package(name="pkg")
    setattr(canonical, prop, [existing()])
    props._merge_list(canonical, prop, getattr(canonical, prop), [duplicate()])
    assert len(getattr(canonical, prop)) == (2 if added else 1)


def test_merge_scalar_reference_forms_do_not_conflict(
    caplog: pytest.LogCaptureFixture,
) -> None:
    canonical = spdx3.software_Package(name="pkg")
    with caplog.at_level(logging.WARNING):
        props._merge_scalar(canonical, "suppliedBy", "urn:agent-1", _agent())
    assert not caplog.records


def test_merge_list_appends_new_scalar_item() -> None:
    canonical = spdx3.software_Package(name="pkg")
    canonical.externalIdentifier = []
    props._merge_list(canonical, "externalIdentifier", [], ["new-item"])
    assert list(canonical.externalIdentifier) == ["new-item"]


def test_merge_dictionary_entries_unions_by_key() -> None:
    canonical = spdx3.ai_AIPackage(name="model", spdxId="urn:t#Model-1")
    canonical.ai_hyperparameter = [spdx3.DictionaryEntry(key="lr", value="0.1")]
    dup_entries = [
        spdx3.DictionaryEntry(key="lr", value="0.5"),
        spdx3.DictionaryEntry(key="epochs", value="10"),
    ]
    props._merge_dictionary_entries(
        canonical, "ai_hyperparameter", canonical.ai_hyperparameter, dup_entries
    )
    entries = {
        e.key: e.value
        for e in canonical.ai_hyperparameter
        if isinstance(e, spdx3.DictionaryEntry)
    }
    assert entries == {"lr": "0.1", "epochs": "10"}


def test_merge_dictionary_entries_noop_when_duplicate_empty() -> None:
    canonical = spdx3.ai_AIPackage(name="model", spdxId="urn:t#Model-1")
    canonical.ai_hyperparameter = [spdx3.DictionaryEntry(key="lr", value="0.1")]
    props._merge_dictionary_entries(
        canonical, "ai_hyperparameter", canonical.ai_hyperparameter, []
    )
    assert len(canonical.ai_hyperparameter) == 1


def _file(name: str | None, digit: str = "", kind: Any = spdx3.software_File) -> Any:
    found = kind(spdxId=f"urn:t#{digit}", **({"name": name} if name else {}))
    if digit:
        sha256 = spdx3.HashAlgorithm.sha256
        found.verifiedUsing = [spdx3.Hash(algorithm=sha256, hashValue=digit * 64)]
    return found


@pytest.mark.parametrize(
    ("held", "own", "named"),
    [
        *((list(order), "e", "b") for order in itertools.permutations("bcd")),
        (["b", "c", "d"], "b", "c"),
        (["b"], "b", None),
        ([], "b", None),
    ],
)
def test_the_smallest_other_digest_of_the_name_is_said(
    held: list[str], own: str, named: str | None, caplog: pytest.LogCaptureFixture
) -> None:
    """Whatever the order: the elements of a document are a set."""
    names = hash_index.NamedDigests()

    def stated(element: Any) -> list[Any]:
        return [(element.name or "", None, one) for one in digests_of(element)]

    def note(name: str | None, digit: str, kind: Any = spdx3.software_File) -> None:
        element = _file(name, digit, kind)
        names.note(element, stated(element))

    for digit in held:
        note("a.py", digit)
    note("b.py", "0")
    note("a.py", "1", spdx3.software_Package)
    note(None, "2")
    for element in (
        _file("a.py", own),
        _file("a.py"),
        _file(None, "3"),
        _file("None", "4"),
    ):
        names.warn_if_other(element, stated(element))
    said = [m.partition("another of that name '")[2][:64] for m in caplog.messages]
    assert said == ([named * 64] if named else [])


@pytest.mark.platform  # fragments on disk
def test_a_digest_gained_in_the_merge_counts(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The first file has none till the second fragment restates it."""

    def node(ident: str, digit: str = "") -> dict[str, Any]:
        found = {"type": "software_File", "spdxId": ident, "name": "a.py"}
        digest = {"type": "Hash", "algorithm": "sha256", "hashValue": digit * 64}
        return {**found, "verifiedUsing": [digest]} if digit else found

    nodes = [node("urn:t#1"), node("urn:t#1", "b"), node("urn:t#2", "c")]
    for number, one in enumerate(nodes):
        graph = fragment_graph([one], ns=f"urn:t:{number}")
        write_fragment(tmp_path / f"{number}.json", graph)
    generate_merged_sbom(tmp_path)
    (said,) = [m for m in caplog.messages if "another of that name" in m]
    assert "b" * 64 in said and "c" * 64 in said


def test_merge_dictionary_entries_keyless_duplicate_entry_is_kept() -> None:
    """A duplicate entry with no ``key`` at all is still appended to the
    merged list (it can never collide on a key), but must not be recorded
    in ``by_key`` -- covers the "key is None" branch inside the loop."""
    canonical = spdx3.ai_AIPackage(name="model", spdxId="urn:t#Model-1")
    canonical_entries = [spdx3.DictionaryEntry(key="a", value="1")]
    canonical.ai_hyperparameter = canonical_entries
    dup_entries = [
        spdx3.DictionaryEntry(value="keyless"),
        spdx3.DictionaryEntry(key="b", value="2"),
    ]

    props._merge_dictionary_entries(
        canonical, "ai_hyperparameter", canonical_entries, dup_entries
    )

    merged = canonical.ai_hyperparameter
    assert len(merged) == 3
    keys = [getattr(entry, "key", None) for entry in merged]
    assert keys.count(None) == 1
    assert "b" in keys


def test_merge_dictionary_entries_all_duplicate_keys_no_change() -> None:
    """When every duplicate entry's key already exists on canonical, the
    merged list has the same length as canonical's -- the function must
    exit without calling setattr() at all."""
    canonical = spdx3.ai_AIPackage(name="model", spdxId="urn:t#Model-1")
    canonical_entries = [spdx3.DictionaryEntry(key="a", value="1")]
    canonical.ai_hyperparameter = canonical_entries
    dup_entries = [spdx3.DictionaryEntry(key="a", value="999")]

    props._merge_dictionary_entries(
        canonical, "ai_hyperparameter", canonical_entries, dup_entries
    )

    merged = canonical.ai_hyperparameter
    assert len(merged) == 1
    assert merged[0] is canonical_entries[0]


def _entry(value: str | None) -> spdx3.DictionaryEntry:
    entry = spdx3.DictionaryEntry(key="lr")
    if value is not None:
        entry.value = value
    return entry


@pytest.mark.parametrize(
    ("kept", "dropped", "result", "warns"),
    [
        ("0.1", "0.5", "0.1", True),
        ("0.1", "0.1", "0.1", False),
        ("0.1", None, "0.1", False),
        (None, "0.5", "0.5", False),
        (None, None, None, False),
        ("[1, 2]", "[1,2]", "[1, 2]", False),
    ],
    ids=["differs", "equal", "dropped-no-value", "kept-no-value", "none", "same-json"],
)
@pytest.mark.parametrize("prop", ["ai_hyperparameter", "ai_metric"])
def test_merge_dictionary_entries_on_a_key_collision(
    prop: str,
    kept: str | None,
    dropped: str | None,
    result: str | None,
    warns: bool,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The canonical value wins; a value it lacks is filled in; a different
    one that is lost says so once, naming the key, the kept and the dropped
    value."""
    canonical = spdx3.ai_AIPackage(name="model", spdxId="urn:t#Model-1")
    setattr(canonical, prop, [_entry(kept)])
    dup = [_entry(dropped), spdx3.DictionaryEntry(key="n", value="1")]
    with caplog.at_level(logging.WARNING, logger="pitloom.assemble.spdx3"):
        props._merge_dictionary_entries(canonical, prop, getattr(canonical, prop), dup)
    entries = {e.key: getattr(e, "value", None) for e in getattr(canonical, prop)}
    assert entries == {"lr": result, "n": "1"}
    messages = [m for m in caplog.messages if m.startswith("Merge: ")]
    assert messages == (
        [
            f"Merge: ELEMENT=urn:t#Model-1: {prop} key 'lr' differs; "
            "kept '0.1', dropped '0.5'"
        ]
        if warns
        else []
    )


def test_merge_dictionary_entries_first_of_two_canonical_duplicates_decides() -> None:
    """Canonical holds ``lr`` twice (no value, then ``0.1``): the first is the
    entry a duplicate fills, as the first of a repeated key wins elsewhere."""
    canonical = spdx3.ai_AIPackage(name="model", spdxId="urn:t#Model-1")
    canonical.ai_hyperparameter = [_entry(None), _entry("0.1")]
    props._merge_dictionary_entries(
        canonical, "ai_hyperparameter", canonical.ai_hyperparameter, [_entry("0.5")]
    )
    values = [getattr(e, "value", None) for e in canonical.ai_hyperparameter]
    assert values == ["0.5", "0.1"]


def test_move_id_leaves_the_index_a_rebuild_would_make() -> None:
    """Also when another object holds the old id, which keeps it."""
    objects = spdx3.SHACLObjectSet()
    first, second, third = _file("a.py", "1"), _file("b.py", "1"), _file("c.py", "3")
    for element in (first, second, third):
        objects.add(element)
    rewrite.move_id(objects, second, "urn:t#2")
    rewrite.move_id(objects, third, "urn:t#4")
    moved = dict(objects.obj_by_id)
    assert moved["urn:t#1"] is first and moved["urn:t#2"] is second
    assert set(moved) == {"urn:t#1", "urn:t#2", "urn:t#4"}
    objects.create_index()
    assert objects.obj_by_id == moved


@pytest.mark.platform  # fragments on disk
def test_taking_a_later_id_does_not_rebuild_the_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The later two of three files share ids, so each file of the first takes
    its later id; the index is rebuilt as often for 30 as for 3."""
    rebuilt: list[None] = []
    reindex = spdx3.SHACLObjectSet.create_index

    def counted(objects: spdx3.SHACLObjectSet) -> None:
        rebuilt.append(None)
        reindex(objects)

    monkeypatch.setattr(spdx3.SHACLObjectSet, "create_index", counted)
    counts = []
    for number in (3, 30):
        folder = tmp_path / str(number)
        folder.mkdir()
        for index, space in enumerate(("urn:b", "urn:a", "urn:a")):
            nodes = [
                {
                    "type": "software_File",
                    "spdxId": f"{space}#F{n}",
                    "name": f"f{n}.py",
                    "verifiedUsing": [
                        {
                            "type": "Hash",
                            "algorithm": "sha256",
                            "hashValue": f"{n:064x}",
                        }
                    ],
                }
                for n in range(number)
            ]
            write_fragment(folder / f"{index}.json", fragment_graph(nodes, ns=space))
        rebuilt.clear()
        merged = json.loads(generate_merged_sbom(folder))["@graph"]
        counts.append(len(rebuilt))
        files = {e["spdxId"] for e in merged if e["type"] == "software_File"}
        assert files == {f"urn:a#F{n}" for n in range(number)}
    assert counts[0] == counts[1]
