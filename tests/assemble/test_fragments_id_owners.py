# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An id two inputs give two elements, which another input refers to: one
``WARNING:`` naming the element taken, and none when no link is in doubt.

See also: test_fragments_unify_promoted_id.py (what such a reference names).
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_id_owners import IdOwners
from pitloom.assemble.spdx3._fragments_renamed import RenamedIds
from pitloom.assemble.spdx3._fragments_rewrite import references_of
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.config import FragmentConfig
from pitloom.logging_config import CODE_ATTR
from tests._license_graph import fragment_graph, write_fragment
from tests._loom_child import run_loom
from tests.core.test_fragments_merge_id_types import _base

_DOCS = "https://spdx.org/spdxdocs"
_CODE = "fragment-id-conflict/reference"
_ONE, _TWO = f"{_DOCS}/a#One", f"{_DOCS}/a#Two"
_SHARED, _OTHER = f"{_DOCS}/s#P", f"{_DOCS}/o#X"

_Element = dict[str, Any]


def _package(spdx_id: str, digest: str | None) -> _Element:
    element: _Element = {"type": "software_Package", "spdxId": spdx_id, "name": "demo"}
    if digest is not None:
        element["verifiedUsing"] = [
            {"type": "Hash", "algorithm": "sha256", "hashValue": digest * 64}
        ]
    return element


def _link(end: str = _SHARED) -> list[_Element]:
    """A package and its relationship to *end*."""
    return [
        {**_package(_OTHER, "c"), "name": "other"},
        {
            "type": "Relationship",
            "spdxId": f"{_DOCS}/o#R",
            "from": _OTHER,
            "to": [end],
            "relationshipType": "contains",
        },
    ]


#: One element of the shared id, another of it, and both under other ids: in
#: three files, so that those ids are kept whatever the order.
_FIRST, _SECOND = [_package(_SHARED, "a")], [_package(_SHARED, "b")]
_BOTH = [_package(_ONE, "a"), _package(_TWO, "b")]
_NAMES = [_BOTH, _BOTH, _BOTH, _FIRST, _SECOND]


def _write(folder: Path, inputs: list[list[_Element]], root: str = "") -> list[str]:
    """*inputs* as the files of *folder*, in order; the last one roots *root*."""
    folder.mkdir(exist_ok=True)
    names = [f"{number}.spdx3.json" for number in range(len(inputs))]
    for name, elements in zip(names, inputs, strict=True):
        roots = [root] if root and name == names[-1] else [elements[0]["spdxId"]]
        document = f"{_DOCS}/doc{name[0]}"
        envelope = {"type": "SpdxDocument", "spdxId": document, "rootElement": roots}
        write_fragment(
            folder / name, fragment_graph([envelope, *elements], ns=f"{document}-c")
        )
    return names


# pylint: disable-next=too-many-arguments
def _merge(
    folder: Path,
    inputs: list[list[_Element]],
    caplog: pytest.LogCaptureFixture,
    *,
    own: tuple[_Element, ...] = (),
    root: str = "",
    adopt: bool = True,
) -> tuple[list[_Element], list[str]]:
    """The merged graph, and the lines of the code under test."""
    caplog.clear()
    configs = [FragmentConfig(path=name) for name in _write(folder, inputs, root)]
    base = _base(list(own))
    merge_fragments(folder, configs, base, adopt_fragment_roots=adopt)
    said = [
        r.getMessage() for r in caplog.records if getattr(r, CODE_ATTR, None) == _CODE
    ]
    return list(json.loads(base.to_json(pretty=True))["@graph"]), said


def _target(graph: list[_Element]) -> str:
    """The end of the relationship under test."""
    (found,) = (e for e in graph if e["type"] == "Relationship")
    return str(found["to"][0])


def _line(taken: str, other: str, number: int = 2) -> str:
    return (
        f"Merge: ELEMENT={_SHARED}: id of {number} elements; a reference to it "
        f"from another input now names {taken}, not {other}; check it is the "
        "right one"
    )


@pytest.mark.parametrize("order", list(itertools.permutations(range(3))), ids=str)
def test_two_elements_folded_away_are_said_once_in_every_order(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, order: tuple[int, ...]
) -> None:
    """The element merged first is taken; two links say it once."""
    links = [*_link(), {**_link()[1], "spdxId": f"{_DOCS}/o#A"}]
    links[-1].update({"type": "Annotation", "subject": _SHARED, "statement": "s"})
    for name in ("from", "to", "relationshipType"):
        del links[-1][name]
    links[-1]["annotationType"] = "other"
    parts = [_FIRST, _SECOND, links]
    graph, said = _merge(
        tmp_path / "f", [_BOTH, _BOTH, _BOTH, *(parts[i] for i in order)], caplog
    )
    taken, other = (_ONE, _TWO) if order.index(0) < order.index(1) else (_TWO, _ONE)
    assert _target(graph) == taken
    assert _SHARED not in {e.get("spdxId") for e in graph}
    assert said == [_line(taken, other)]


@pytest.mark.parametrize("order", list(itertools.permutations(range(4))), ids=str)
def test_one_that_keeps_the_id_is_said_once_in_every_order(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, order: tuple[int, ...]
) -> None:
    """One element has the id, the other is folded or has a new one."""
    parts = [_FIRST, _SECOND, _BOTH, _link()]
    graph, said = _merge(tmp_path / "f", [parts[i] for i in order], caplog)
    packages = {e["spdxId"] for e in graph if e["type"] == "software_Package"}
    (other,) = packages - {_target(graph), _OTHER}
    assert said == [_line(_target(graph), other)]


_AS_ONE = [_package(_SHARED, "a")]


@pytest.mark.parametrize(
    "inputs",
    [
        [*_NAMES, _link(_ONE)],
        [_FIRST, _SECOND, _link(_OTHER)],
        [_BOTH, _FIRST, _AS_ONE, _link()],
        [_BOTH, _BOTH, _BOTH, _FIRST, _AS_ONE, _link()],
        [*_NAMES[:3], [*_FIRST, *_link()], _SECOND],
        [*_NAMES[:3], _FIRST, [*_SECOND, *_link()]],
    ],
    ids=["unnamed", "unnamed-kept", "one", "one-folded", "own-first", "own-later"],
)
def test_a_link_that_is_not_in_doubt_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, inputs: list[list[_Element]]
) -> None:
    """Nothing names the id; its elements are one; the input that names it
    holds an element of it."""
    for number, order in enumerate((inputs, inputs[::-1])):
        assert not _merge(tmp_path / str(number), order, caplog)[1]


def test_three_elements_of_an_id_are_counted(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The one that has the id in the end is taken, and the first other by
    id is named."""
    third = [_package(_SHARED, "d")]
    _, said = _merge(
        tmp_path / "f", [_BOTH, _BOTH, _BOTH, _SECOND, _FIRST, third, _link()], caplog
    )
    assert said == [_line(_SHARED, _ONE, 3)]


def _again() -> list[_Element]:
    """:func:`_link` of another file: other elements, the same end."""
    first, second = _link()
    first = {**first, "spdxId": f"{_DOCS}/q#X", "name": "more"}
    first["verifiedUsing"] = _package("", "e")["verifiedUsing"]
    return [first, {**second, "spdxId": f"{_DOCS}/q#R", "from": first["spdxId"]}]


@pytest.mark.parametrize(
    ("order", "ends"),
    [
        ((0, 0, 0, 1, 3, 2), [_ONE]),
        ((0, 0, 0, 1, 2, 3), [_SHARED]),
        ((3, 0, 0, 0, 1, 2), [_SHARED]),
        ((0, 0, 0, 1, 3, 2, 4), [_ONE, _SHARED]),
        ((1, 3, 0, 0, 0, 2), [_ONE]),
    ],
    ids=["before", "after", "first", "both", "renamed"],
)
def test_the_line_names_what_the_link_names(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    order: tuple[int, ...],
    ends: list[str],
) -> None:
    """The first element of the id is folded away, and a later one keeps it:
    a link is to the one its file met."""
    third = [_package(_SHARED, "d")]
    parts = [[_package(_ONE, "a")], _FIRST, third, _link(), _again()]
    graph, (line,) = _merge(tmp_path / "f", [parts[i] for i in order], caplog)
    links = {e["spdxId"]: e["to"][0] for e in graph if e["type"] == "Relationship"}
    assert [links[key] for key in sorted(links)] == ends
    (other,) = {_ONE, _SHARED} - {ends[0]}
    if len(ends) == 1:
        assert line == _line(ends[0], other)
    else:
        assert f"other inputs now name {_ONE} or {_SHARED}, by file order; " in line


def test_the_line_follows_an_element_given_another_id_later(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    first = [_package(f"{_DOCS}/n#P", "a")]
    inputs = [first, first, _FIRST, _link(), _BOTH, _BOTH, _BOTH, _SECOND]
    graph, said = _merge(tmp_path / "f", inputs, caplog)
    assert _target(graph) == _ONE and said == [_line(_ONE, _TWO)]


@pytest.mark.parametrize("held_as", [_SHARED, _ONE], ids=["kept", "folded"])
def test_a_licence_two_files_hold_is_one(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, held_as: str
) -> None:
    """Under its own id, or both copies as a third file's."""
    licence = {
        "type": "simplelicensing_LicenseExpression",
        "spdxId": _SHARED,
        "simplelicensing_licenseExpression": "MIT",
    }
    link = _link()
    link[1]["relationshipType"] = "hasDeclaredLicense"
    held = [{**licence, "spdxId": held_as}]
    graph, said = _merge(tmp_path / "f", [held, [licence], [licence], link], caplog)
    assert _target(graph) == held_as and not said


def test_a_licence_names_an_id_by_its_uri(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    expression = {
        "type": "simplelicensing_LicenseExpression",
        "spdxId": f"{_DOCS}/o#L",
        "simplelicensing_licenseExpression": "LicenseRef-a",
        "simplelicensing_customIdToUri": [
            {"type": "DictionaryEntry", "key": "LicenseRef-a", "value": _SHARED}
        ],
    }
    _, said = _merge(tmp_path / "f", [*_NAMES, [expression]], caplog)
    assert said == [_line(_ONE, _TWO)]


def test_the_base_document_can_be_the_one_that_refers(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A project's own elements name the id, or are one of the two."""
    graph, said = _merge(tmp_path / "f", _NAMES, caplog, own=tuple(_link()))
    assert _target(graph) == _ONE and said == [_line(_ONE, _TWO)]
    graph, (line,) = _merge(
        tmp_path / "e", [_FIRST, _SECOND], caplog, own=tuple(_link())
    )
    assert _target(graph) == _SHARED and f"now names {_SHARED}, not " in line
    own = tuple(_FIRST)
    graph, (line,) = _merge(tmp_path / "g", [_SECOND, _link()], caplog, own=own)
    assert f"now names {_SHARED}, not " in line
    own = (*_FIRST, *_link())
    assert not _merge(tmp_path / "h", [_SECOND], caplog, own=own)[1]


@pytest.mark.parametrize("adopt", [True, False], ids=["merge", "project"])
def test_a_root_is_a_reference_where_it_is_kept(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, adopt: bool
) -> None:
    """``loom merge`` keeps the roots of its files; a project has its own."""
    inputs = [*_NAMES, _link(_OTHER)]
    _, said = _merge(tmp_path / "f", inputs, caplog, root=_SHARED, adopt=adopt)
    assert said == ([_line(_ONE, _TWO)] if adopt else [])


def test_a_link_two_files_hold_is_said_as_it_stands(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The second file's reference is taken as the other element, and folded
    into a link that names the first: only that one is named."""
    ones = [[_package(_ONE, "a")]] * 3
    third = [_package(_SHARED, "d")]
    graph, said = _merge(
        tmp_path / "f", [_link(), *ones, _FIRST, _link(), third], caplog
    )
    assert _target(graph) == _ONE and said == [_line(_ONE, _SHARED)]


@pytest.mark.parametrize("first", [_OTHER, _SHARED], ids=["gone", "stays"])
def test_a_reference_no_longer_in_the_document_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, first: str
) -> None:
    """Of two files' relationship of one id, what the first says stays."""
    ends = [_SHARED, _OTHER] if first == _SHARED else [_OTHER, _SHARED]
    links = [[_link()[0], {**_link(_OTHER)[1], "from": end}] for end in ends]
    graph, said = _merge(tmp_path / "f", [_FIRST, _SECOND, *links], caplog)
    (held,) = (e for e in graph if e["type"] == "Relationship")
    assert held["from"] == first
    assert len(said) == (first == _SHARED)


def test_a_reference_that_went_is_not_found_in_another_field(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The kept link names the element itself, in its other end."""
    first, second = _link(_ONE), _link(_OTHER)
    second[1]["from"] = _SHARED
    graph, said = _merge(tmp_path / "f", [*_NAMES, first, second], caplog)
    (held,) = (e for e in graph if e["type"] == "Relationship")
    assert held["from"] == _OTHER and _ONE in held["to"]
    assert not said


@pytest.mark.parametrize("held", [True, False], ids=["held", "folded"])
def test_the_creator_of_an_element_is_a_reference(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, held: bool
) -> None:
    """The ``CreationInfo`` of an element names the id; one whose element is
    folded away is not written."""
    agents = [
        [{"type": kind, "spdxId": _SHARED, "name": "x"}]
        for kind in ("Person", "Organization")
    ]
    names = _write(tmp_path / "f", [*agents, _link()[:1]])
    last = tmp_path / "f" / names[-1]
    document = json.loads(last.read_text(encoding="utf-8"))
    (made,) = (e for e in document["@graph"] if e["type"] == "CreationInfo")
    made["createdBy"] = [_SHARED]
    last.write_text(json.dumps(document), encoding="utf-8")
    base = _base([] if held else _link()[:1])
    configs = [FragmentConfig(path=name) for name in names]
    merge_fragments(tmp_path / "f", configs, base, adopt_fragment_roots=True)
    said = [r for r in caplog.records if getattr(r, CODE_ATTR, None) == _CODE]
    assert len(said) == held


@pytest.mark.parametrize("ours", [True, False], ids=["replaced", "kept"])
def test_an_element_no_longer_in_the_document_is_not_named(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, ours: bool
) -> None:
    """A licence Pitloom concluded goes when a file concludes another."""
    shared = f"{_DOCS}/s#R"
    package = _package(_ONE, "a")
    if ours:
        package["comment"] = (
            "Metadata provenance/2: license_concluded: Source: LICENSE | Kind: file"
            " | Asserter: sbom-tool | Basis: inferred | Value: MIT"
        )

    def concluded(licence: str, rel_id: str, name: str) -> list[_Element]:
        expression = {
            "type": "simplelicensing_LicenseExpression",
            "spdxId": f"{_DOCS}/{name}#L",
            "simplelicensing_licenseExpression": licence,
        }
        rel = {**_link(f"{_DOCS}/{name}#L")[1], "spdxId": rel_id, "from": _ONE}
        return [expression, {**rel, "relationshipType": "hasConcludedLicense"}]

    note = {
        "type": "Annotation",
        "spdxId": f"{_DOCS}/o#N",
        "annotationType": "other",
        "subject": shared,
        "statement": "s",
    }
    inputs = [
        [{**_package(shared, "e"), "name": "shared"}],
        [package, *concluded("MIT", shared, "m")],
        [_package(_ONE, "a"), *concluded("ISC", f"{_DOCS}/i#R", "i")],
        [_link()[0], note],
    ]
    graph, said = _merge(tmp_path / "f", inputs, caplog)
    left = [e for e in graph if e.get("relationshipType") == "hasConcludedLicense"]
    assert len(left) == (1 if ours else 2)
    assert len(said) == (0 if ours else 1)


@pytest.mark.parametrize("place", range(6))
def test_a_root_is_said_wherever_its_file_comes(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, place: int
) -> None:
    inputs = [*_NAMES]
    inputs.insert(place, _link(_OTHER))
    names = _write(tmp_path / "f", inputs)
    file = tmp_path / "f" / names[place]
    document = json.loads(file.read_text(encoding="utf-8"))
    (envelope,) = (e for e in document["@graph"] if e["type"] == "SpdxDocument")
    envelope["rootElement"] = [_SHARED]
    file.write_text(json.dumps(document), encoding="utf-8")
    base = _base([])
    configs = [FragmentConfig(path=name) for name in names]
    merge_fragments(tmp_path / "f", configs, base, adopt_fragment_roots=True)
    said = [m for m in caplog.messages if f"ELEMENT={_SHARED}: id of 2 elements" in m]
    assert said == [_line(_ONE, _TWO)]


def test_a_relationship_folded_later_is_named_by_the_one_kept(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Of two relationships of one id, one restates a third, which is kept."""
    shared, kept = f"{_DOCS}/s#R", f"{_DOCS}/o#R"
    ends = [_package(_ONE, "a"), {**_package(_TWO, "b"), "name": "two"}]
    held = {**_link(_TWO)[1], "from": _ONE, "relationshipType": "descendantOf"}
    note = {
        "type": "Annotation",
        "spdxId": f"{_DOCS}/o#N",
        "annotationType": "other",
        "subject": shared,
        "statement": "s",
    }
    again = {**held, "spdxId": shared}
    other = {**again, "from": _TWO, "to": [_ONE]}
    inputs = [[*ends, held], [*ends, again], [*ends, other], [_link()[0], note]]
    graph, (line,) = _merge(tmp_path / "f", inputs, caplog)
    ids = {e["spdxId"] for e in graph if e["type"] == "Relationship"}
    (new_id,) = ids - {kept}
    assert f"ELEMENT={shared}: id of 2 elements; " in line
    assert f" now names {kept}, not {new_id}; " in line


def test_what_is_folded_is_followed_by_its_last_id(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A reference held by an element folded into one of another id, to a
    record that another replaced in the end."""

    def annotation(spdx_id: str) -> spdx3.Annotation:
        found = spdx3.Annotation()
        found.spdxId = spdx_id
        return found

    one, two, written = (annotation(f"{_DOCS}/{n}#A") for n in "abw")
    kept, folded = annotation(f"{_DOCS}/k#N"), annotation(f"{_DOCS}/f#N")
    folded.subject = _SHARED
    owners = IdOwners([kept], {_SHARED: one}.get)
    owners.fold(_SHARED, annotation(_SHARED), one)
    owners.fold(_SHARED, annotation(_SHARED), two)
    owners.fold(str(folded.spdxId), folded, kept)
    owners.point([folded], (), {str(folded.spdxId)}, {_SHARED: _SHARED})
    kept.subject = str(written.spdxId)
    ids = RenamedIds()
    ids.replaced = {str(one.spdxId): str(written.spdxId)}
    owners.say([kept, two, written], ids, ())
    assert caplog.messages == [_line(str(written.spdxId), str(two.spdxId))]


def test_the_references_of_objects_that_hold_each_other_are_read_once() -> None:
    """An agent with no id, made by itself."""
    note, made, agent = spdx3.Annotation(), spdx3.CreationInfo(), spdx3.Person()
    note.subject = _ONE
    note.creationInfo = agent.creationInfo = made
    made.createdBy = [agent, _TWO]
    assert references_of(note) == {("subject", _ONE), ("createdBy", _TWO)}


def _project(folder: Path, names: list[str]) -> list[str]:
    files = ", ".join(f'"f/{name}"' for name in names)
    (folder / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0.0"\n\n'
        f"[tool.pitloom.fragment]\nfiles = [{files}]\n",
        encoding="utf-8",
    )
    return ["project", str(folder)]


@pytest.mark.platform  # child processes, paths
@pytest.mark.parametrize("surface", ["merge", "project"])
def test_every_surface_says_it_once(tmp_path: Path, surface: str) -> None:
    names = _write(tmp_path / "f", [*_NAMES, _link()])
    if surface == "merge":
        argv = ["merge", str(tmp_path / "f")]
    else:
        argv = _project(tmp_path, names)
    out = tmp_path / "out.json"
    done = run_loom([*argv, "-o", str(out)], tmp_path)
    assert done.returncode == 0, done.stderr
    lines = [ln for ln in done.stderr.decode().splitlines() if _CODE in ln]
    assert lines == [f"WARNING: {_line(_ONE, _TWO)} [{_CODE}]"]
    assert (
        _target(
            [
                e
                for e in json.loads(out.read_text(encoding="utf-8"))["@graph"]
                if e["type"] != "Relationship" or e["spdxId"] == f"{_DOCS}/o#R"
            ]
        )
        == _ONE
    )
