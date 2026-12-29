# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A merge loses no licence that a document states and gives a package none
that no document states, whatever the order of the files.

See also: tests/assemble/test_fragments_concluded.py (a conclusion that
replaces Pitloom's) and tests/assemble/test_fragments_one_edge.py (two
relationships of one id).
"""

from __future__ import annotations

import itertools
import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from tests._code_records import coded
from tests._license_graph import fragment_graph, license_value
from tests._root_licence import Sources, graph_of_sbom, said, write_project

from .fragment_licences_shared import (
    NS,
    as_an_earlier_release,
    build_sbom,
    concluding,
    licence_values,
    merge_files,
    package_of,
)

pytestmark = pytest.mark.platform

_CLASH = "fragment-id-conflict"
_EXPRESSION = "simplelicensing_LicenseExpression"
_TEXT = "simplelicensing_SimpleLicensingText"
_HASH_REF = "LicenseRef-loom-text-0123456789abcdef"
_FIELDS = {
    _EXPRESSION: "simplelicensing_licenseExpression",
    _TEXT: "simplelicensing_licenseText",
}


def _stating(
    tmp: Path, name: str, licences: dict[str, str], kind: str = _EXPRESSION
) -> Path:
    """A document of a package *name* that declares each of *licences*, by
    the number of its element: ids any document of these numbers so."""
    package = f"{NS}#{name}"
    elements: list[dict[str, Any]] = [
        {"type": "software_Package", "spdxId": package, "name": name}
    ]
    for number, value in licences.items():
        elements += [
            {"type": kind, "spdxId": f"{NS}#L{number}", _FIELDS[kind]: value},
            {
                "type": "Relationship",
                "spdxId": f"{NS}#R{name}{number}",
                "from": package,
                "to": [f"{NS}#L{number}"],
                "relationshipType": "hasDeclaredLicense"
                if kind == _EXPRESSION
                else "other",
            },
        ]
    path = tmp / f"{name}.spdx3.json"
    path.write_text(
        json.dumps(fragment_graph(elements, f"{NS}-{name}")), encoding="utf-8"
    )
    return path


def _licences_of(graph: list[dict[str, Any]]) -> dict[str, list[str]]:
    """The licences each package of *graph* is related to, by its name."""
    by_id = {e["spdxId"]: e for e in graph if "spdxId" in e}
    found: dict[str, list[str]] = {}
    for edge in graph:
        if edge["type"] == "Relationship" and edge["relationshipType"] in (
            "hasDeclaredLicense",
            "other",
        ):
            to = [str(license_value(by_id[end])) for end in edge["to"]]
            found.setdefault(by_id[edge["from"]]["name"], []).extend(to)
    return {name: sorted(values) for name, values in found.items()}


@pytest.mark.parametrize("kind", [_EXPRESSION, _TEXT], ids=["expression", "text"])
def test_two_licences_of_one_id_are_two(
    tmp_path: Path, kind: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Each package keeps the licence its document states."""
    stated = {"one": "MIT", "two": "ISC", "three": "Zlib"}
    files = [_stating(tmp_path, n, {"1": v}, kind) for n, v in stated.items()]
    for order in itertools.permutations(files):
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="pitloom"):
            graph = merge_files(tmp_path, order)
        assert _licences_of(graph) == {n: [v] for n, v in stated.items()}
        assert licence_values(graph) == sorted(stated.values())
        lines = [m for c, m in coded(caplog) if c == _CLASH]
        assert len(lines) == 2
        assert all("of different licences; both kept" in line for line in lines)


def test_a_licence_whose_id_another_has_is_the_one_held(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Two documents number the same two licences the other way round: two
    elements, no line, as nothing got an id of its own."""
    files = [
        _stating(tmp_path, "one", {"1": "MIT", "2": "ISC"}),
        _stating(tmp_path, "two", {"1": "isc", "3": "MIT", "2": "Mit"}),
    ]
    for order in itertools.permutations(files):
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="pitloom"):
            graph = merge_files(tmp_path, order)
        assert len(licence_values(graph)) == 2
        assert {
            k: sorted(map(str.upper, v)) for k, v in _licences_of(graph).items()
        } == {
            "one": ["ISC", "MIT"],
            "two": ["ISC", "MIT"],
        }
        assert not [m for c, m in coded(caplog) if c is not None]


@pytest.mark.parametrize("other", ["mit", ""], ids=["respelt", "blank"])
def test_one_licence_of_one_id_stays_one(tmp_path: Path, other: str) -> None:
    """Another spelling of the expression, or an element that states none, is
    the licence of that id."""
    files = [
        _stating(tmp_path, "one", {"1": "MIT"}),
        _stating(tmp_path, "two", {"1": other}),
    ]
    for order in itertools.permutations(files):
        graph = merge_files(tmp_path, order)
        assert [v.upper() for v in licence_values(graph)] == ["MIT"]


def test_a_merge_repeated_with_a_part_adds_no_licence(tmp_path: Path) -> None:
    stated = {"one": ["MIT"], "two": ["ISC"]}
    files = [_stating(tmp_path, n, {"1": v}) for n, (v,) in stated.items()]
    once = tmp_path / "once.spdx3.json"
    merge_files(tmp_path, files)
    once.write_bytes((tmp_path / "merged.spdx3.json").read_bytes())
    for order in ([a, b] for f in files for a, b in ((once, f), (f, once))):
        again = merge_files(tmp_path, order)
        assert licence_values(again) == ["ISC", "MIT"]
        assert _licences_of(again) == stated


def _without_provenance(sbom: Path) -> Path:
    """A copy of *sbom* that does not say whose its conclusion is."""
    document = json.loads(sbom.read_text(encoding="utf-8"))
    notes = {e["spdxId"] for e in document["@graph"] if e["type"] == "Annotation"}
    kept = [e for e in document["@graph"] if e.get("spdxId") not in notes]
    for element in kept:
        if element["type"] == "software_Package":
            element.pop("comment")
        if "element" in element:
            element["element"] = [i for i in element["element"] if i not in notes]
        if element["type"] == "SpdxDocument":  # else it is the same document
            element["spdxId"] = f"{NS}-copy"
    document["@graph"] = kept
    copy = sbom.with_name("copy.spdx3.json")
    copy.write_text(json.dumps(document), encoding="utf-8")
    return copy


def test_a_conclusion_not_pitlooms_under_its_id_stays(tmp_path: Path) -> None:
    sbom = build_sbom(tmp_path)
    package = package_of(sbom)
    files = [
        sbom,
        _without_provenance(sbom),
        concluding(tmp_path, package, "Apache-2.0"),
    ]
    for order in itertools.permutations(files):
        graph = merge_files(tmp_path, order)
        assert said(graph, package).concluded == ["Apache-2.0", "MIT"], order


def test_a_licence_folded_then_dropped_leaves_no_event(tmp_path: Path) -> None:
    """``GPL-2.0-only`` is only Pitloom's conclusion, in both SBOMs."""
    sboms = [
        build_sbom(tmp_path / n, "GPL-2.0", f'dependencies = ["{n}"]\n')
        for n in ("six", "idna")
    ]
    parts = [
        concluding(tmp_path, package_of(s), "ISC", name=n)
        for n, s in zip("ab", sboms, strict=True)
    ]
    assert "GPL-2.0-only" in licence_values(merge_files(tmp_path, sboms))
    for order in itertools.permutations([*sboms, *parts]):
        graph = merge_files(tmp_path, order)
        packages = [
            e["spdxId"]
            for e in graph
            if e["type"] == "software_Package" and e["name"] == "demo"
        ]
        assert packages and all(
            said(graph, one).concluded == ["ISC"] for one in packages
        )
        assert "GPL-2.0-only" not in licence_values(graph)
        ids = {e.get("spdxId") for e in graph}
        events = [e for e in graph if '"unification"' in e.get("statement", "")]
        assert events and {e["subject"] for e in events} <= ids


def test_two_digests_of_a_licence_are_said_as_such(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Of one text: the line says the digests differ, not the licences."""
    files = [_stating(tmp_path, name, {"1": ""}) for name in ("one", "two")]
    for digit, file in zip("12", files, strict=True):
        held = json.loads(file.read_text(encoding="utf-8"))
        (licence,) = [e for e in held["@graph"] if e["type"] == _EXPRESSION]
        digest = {"type": "Hash", "algorithm": "sha256", "hashValue": digit * 64}
        licence["verifiedUsing"] = [digest]
        file.write_text(json.dumps(held), encoding="utf-8")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        merge_files(tmp_path, files)
    (line,) = [m for c, m in coded(caplog) if c == _CLASH]
    assert "of different sha256 digests; both kept" in line


def test_a_licence_a_document_roots_stays(tmp_path: Path) -> None:
    """Though only Pitloom concluded it, and a fragment concludes another."""
    sbom = build_sbom(tmp_path, "GPL-2.0")
    held = json.loads(sbom.read_text(encoding="utf-8"))
    (licence,) = [
        e["spdxId"]
        for e in held["@graph"]
        if e.get(_FIELDS[_EXPRESSION]) == "GPL-2.0-only"
    ]
    (document,) = [e for e in held["@graph"] if e["type"] == "SpdxDocument"]
    document["rootElement"].append(licence)
    sbom.write_text(json.dumps(held), encoding="utf-8")
    package = package_of(sbom)
    for order in itertools.permutations([sbom, concluding(tmp_path, package, "ISC")]):
        graph = merge_files(tmp_path, order)
        assert said(graph, package).concluded == ["ISC"]
        assert licence in {e.get("spdxId") for e in graph}


def _mapping(tmp: Path, name: str, text: str, expression: str, mapped: bool) -> Path:
    """A package *name* under *expression*, whose reference is *text*; ids
    any document numbers so."""
    package, wrapper = f"{NS}#{name}", f"{NS}#E"
    entry = {"type": "DictionaryEntry", "key": "LicenseRef-x", "value": f"{NS}#T"}
    elements: list[dict[str, Any]] = [
        {"type": "software_Package", "spdxId": package, "name": name},
        {"type": _TEXT, "spdxId": f"{NS}#T", _FIELDS[_TEXT]: text},
        {
            "type": _EXPRESSION,
            "spdxId": wrapper,
            _FIELDS[_EXPRESSION]: expression,
            **({"simplelicensing_customIdToUri": [entry]} if mapped else {}),
        },
        {
            "type": "Relationship",
            "spdxId": f"{NS}#R{name}",
            "from": package,
            "to": [wrapper],
            "relationshipType": "hasDeclaredLicense",
        },
    ]
    path = tmp / f"{name}.spdx3.json"
    path.write_text(
        json.dumps(fragment_graph(elements, f"{NS}-{name}")), encoding="utf-8"
    )
    return path


def _texts_of(graph: list[dict[str, Any]]) -> dict[str, str]:
    """The text each package of *graph* is under, by its name."""
    by_id = {e["spdxId"]: e for e in graph if "spdxId" in e}
    found: dict[str, str] = {}
    for edge in graph:
        if edge.get("relationshipType") == "hasDeclaredLicense":
            (end,) = edge["to"]
            (entry,) = by_id[end]["simplelicensing_customIdToUri"]
            text = by_id[entry["value"]][_FIELDS[_TEXT]]
            found[by_id[edge["from"]]["name"]] = text
    return found


@pytest.mark.parametrize("own_id", [False, True], ids=["one-id", "two-ids"])
@pytest.mark.parametrize(
    "expression",
    ["LicenseRef-x", "MIT AND LicenseRef-x", f"{_HASH_REF} AND LicenseRef-x"],
    ids=["reference", "compound", "after-a-hash"],
)
def test_a_reference_to_another_text_is_another_licence(
    tmp_path: Path, expression: str, own_id: bool
) -> None:
    """An expression names the text by a string, which follows the text when
    that gets another id."""
    stated = {"one": "Do as you like.", "two": "Ask first."}
    files = [_mapping(tmp_path, n, t, expression, True) for n, t in stated.items()]
    if own_id:
        held = files[1].read_text(encoding="utf-8")
        files[1].write_text(held.replace(f"{NS}#E", f"{NS}#E2"), encoding="utf-8")
    for order in itertools.permutations(files):
        graph = merge_files(tmp_path, order)
        assert _texts_of(graph) == stated
        once = tmp_path / "once.spdx3.json"
        once.write_bytes((tmp_path / "merged.spdx3.json").read_bytes())
        for pair in ([a, b] for f in files for a, b in ((once, f), (f, once))):
            again = merge_files(tmp_path, pair)  # adds nothing
            assert _texts_of(again) == stated
            assert [e["type"] for e in again].count(_EXPRESSION) == 2


@pytest.mark.parametrize("mapped", [True, False], ids=["mapped", "unmapped"])
@pytest.mark.parametrize("expression", ["LicenseRef-x", "MIT AND LicenseRef-x"])
def test_a_reference_to_the_same_text_is_one_licence(
    tmp_path: Path, expression: str, mapped: bool
) -> None:
    """So is one that does not say what the reference is."""
    files = [
        _mapping(tmp_path, "one", "Ask first.", expression, True),
        _mapping(tmp_path, "two", "Ask first.", expression, mapped),
    ]
    for order in itertools.permutations(files):
        graph = merge_files(tmp_path, order)
        assert _texts_of(graph) == dict.fromkeys(("one", "two"), "Ask first.")
        assert [e["type"] for e in graph].count(_EXPRESSION) == 1


def test_a_reference_the_expression_does_not_use_tells_nothing(tmp_path: Path) -> None:
    files = [_mapping(tmp_path, n, f"Text {n}.", "MIT", True) for n in ("one", "two")]
    for order in itertools.permutations(files):
        graph = merge_files(tmp_path, order)
        assert [e["type"] for e in graph].count(_EXPRESSION) == 1


def test_a_reference_to_another_address_is_another_licence(tmp_path: Path) -> None:
    files = [_mapping(tmp_path, n, "T", "LicenseRef-x", True) for n in ("one", "two")]
    stated = {n: f"https://{n}.example/licence" for n in ("one", "two")}
    for file, address in zip(files, stated.values(), strict=True):
        text = file.read_text(encoding="utf-8")
        old, new = (f'"value": "{one}"' for one in (f"{NS}#T", address))
        assert old in text
        file.write_text(text.replace(old, new), encoding="utf-8")
    for order in itertools.permutations(files):
        graph = merge_files(tmp_path, order)
        by_id = {e["spdxId"]: e for e in graph if "spdxId" in e}
        found = {
            by_id[e["from"]]["name"]: by_id[e["to"][0]]["simplelicensing_customIdToUri"]
            for e in graph
            if e.get("relationshipType") == "hasDeclaredLicense"
        }
        assert {name: one[0]["value"] for name, one in found.items()} == stated


def test_a_reference_to_a_text_folded_since_is_to_the_one_kept(tmp_path: Path) -> None:
    """The first file names the text of the second, which is its own text."""
    first, second, third = (
        _mapping(tmp_path, n, "Ask first.", "LicenseRef-x", True)
        for n in ("one", "two", "three")
    )
    for file, old, new in (
        (first, f'"value": "{NS}#T"', f'"value": "{NS}#T2"'),
        (second, f'"spdxId": "{NS}#T"', f'"spdxId": "{NS}#T2"'),
        (second, f'"value": "{NS}#T"', f'"value": "{NS}#T2"'),
    ):
        text = file.read_text(encoding="utf-8")
        assert old in text
        file.write_text(text.replace(old, new), encoding="utf-8")
    graph = merge_files(tmp_path, [first, second, third])
    assert _texts_of(graph) == dict.fromkeys(("one", "two", "three"), "Ask first.")
    assert [e["type"] for e in graph].count(_EXPRESSION) == 1


def test_a_project_and_its_fragment_share_a_licence_text(tmp_path: Path) -> None:
    """Pitloom names a text by its hash: the wrapper of each is one."""
    table = 'license = {text = "Do as you like, but ask first."}\n'
    other = write_project(tmp_path / "other", Sources(table))
    config = other / "pyproject.toml"
    config.write_bytes(config.read_bytes().replace(b'"1.0"', b'"2.0"'))
    root = write_project(tmp_path / "demo", Sources(table))
    generate_project_sbom(other, output_path=root / "other.spdx3.json", offline=True)
    with (root / "pyproject.toml").open("ab") as file:
        file.write(b'[tool.pitloom.fragment]\nfiles = ["other.spdx3.json"]\n')
    graph = graph_of_sbom(generate_project_sbom(root, offline=True))
    kinds = [e["type"] for e in graph]
    assert "other.spdx3.json" in json.dumps(graph)  # merged
    assert (kinds.count(_TEXT), kinds.count(_EXPRESSION)) == (1, 1)


def _as(whose: str, tmp: Path) -> Path:
    """An SBOM of the project that concludes MIT, one document for each
    *whose* its provenance says the conclusion is."""
    sbom = build_sbom(tmp / whose)
    if whose == "detected":
        as_an_earlier_release(sbom)
    return _without_provenance(sbom) if whose == "person" else sbom


def _as_another_document(sbom: Path) -> Path:
    """*sbom* with all ids of another document but its package's."""
    package, text = package_of(sbom), sbom.read_text(encoding="utf-8")
    moved = package.replace("spdxdocs/demo-", "spdxdocs/o-")
    text = text.replace("spdxdocs/demo-", "spdxdocs/o-")
    sbom.write_text(text.replace(f'"{moved}"', f'"{package}"'), encoding="utf-8")
    return sbom


@pytest.mark.parametrize(
    "whose, concluded",
    [
        (("pitloom", "person"), ["MIT"]),
        (("detected", "person"), ["MIT"]),
        (("pitloom", "detected"), ["MIT"]),
    ],
    ids="-".join,
)
def test_a_conclusion_of_two_documents_is_the_least_pitlooms(
    tmp_path: Path, whose: tuple[str, str], concluded: list[str]
) -> None:
    """Of one id in both. Beside Pitloom's conclusion of ISC, which one that
    does not say it is Pitloom's replaces: a person's, or an earlier
    release's."""
    pair = [_as(one, tmp_path) for one in whose]
    for number, file in enumerate(pair):  # two documents
        text = file.read_text(encoding="utf-8")
        (document,) = (
            e["spdxId"]
            for e in json.loads(text)["@graph"]
            if e["type"] == "SpdxDocument"
        )
        text = text.replace(f'"{document}"', f'"{NS}-{number}"')
        file.write_text(text, encoding="utf-8")
    isc = _as_another_document(build_sbom(tmp_path / "isc", "ISC"))
    package = package_of(pair[0])
    for order in itertools.permutations([*pair, isc]):
        assert said(merge_files(tmp_path, order), package).concluded == concluded
