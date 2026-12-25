# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A merge whose document would name an element of the wrong type fails with
its code (``reference-type-invalid``), as the bindings refuse to read it.

See also: tests/assemble/test_fragments_licenses.py (licence relationships).
"""

from __future__ import annotations

import inspect
import io
import itertools
import json
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom import __main__
from pitloom.assemble import FragmentMergeError, generate_merged_sbom
from pitloom.assemble.spdx3._fragments_reference_types import (
    REFERENCE_TYPES,
    raise_on_reference_types,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._license_graph import fragment_graph, write_fragment
from tests.assemble.embed_surfaces_shared import demo_project

pytestmark = pytest.mark.platform  # fragments on disk

_ONE, _TWO = "https://example.org/one", "https://example.org/two"
_CODE = "reference-type-invalid"


def _element(ident: str, kind: str = "software_Package", **more: Any) -> dict[str, Any]:
    return {"type": kind, "spdxId": ident, "name": ident[-1], **more}


def _merge(folder: Path, *graphs: dict[str, Any]) -> str:
    for number, graph in enumerate(graphs):
        write_fragment(folder / f"{number}.json", graph)
    return generate_merged_sbom(folder)


def _one(
    prop: str, value: Any, kind: str = "software_Package", count: int = 1
) -> dict[str, Any]:
    """The fragment whose *count* elements, or their creation info, have *prop*."""
    of_info = prop in ("createdBy", "createdUsing")
    more = {} if of_info else {prop: value}
    names = [f"{_ONE}#{letter}" for letter in "10"[-count:]]
    graph = fragment_graph([_element(i, kind, **more) for i in names], ns=_ONE)
    if of_info:
        info = next(e for e in graph["@graph"] if e["type"] == "CreationInfo")
        info[prop] = value
    return graph


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", "") == _CODE
    ]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    ("prop", "value", "wanted"),
    [
        ("suppliedBy", f"{_TWO}#Q", "Agent"),
        ("originatedBy", [f"{_TWO}#Q"], "Agent"),
        ("createdBy", [f"{_TWO}#Q"], "Agent"),
        ("createdUsing", [f"{_TWO}#Q"], "Tool"),
        ("verifiedUsing", [f"{_TWO}#Q"], "IntegrityMethod"),
        ("software_contentIdentifier", [f"{_TWO}#Q"], "software_ContentIdentifier"),
    ],
)
def test_a_reference_to_an_element_of_another_type_fails(
    prop: str,
    value: Any,
    wanted: str,
    reverse: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """In either order; of two elements of one creation info, the first by id."""
    graphs = [
        _one(prop, value, count=2 if prop.startswith("created") else 1),
        fragment_graph([_element(f"{_TWO}#Q")], ns=_TWO),
    ]
    with pytest.raises(FragmentMergeError) as failure:
        _merge(tmp_path, *(reversed(graphs) if reverse else graphs))
    assert getattr(failure.value, "pitloom_code", None) == _CODE
    (line,) = _said(caplog)
    assert f"ELEMENT={_ONE}#0: {prop} names {_TWO}#Q, " in line
    assert f"which is of the type software_Package, not {wanted};" in line


@pytest.mark.parametrize(
    ("prop", "value", "kind"),
    [
        ("suppliedBy", f"{_TWO}#Q", "Organization"),
        ("suppliedBy", f"{_TWO}#Q", "Agent"),
        ("originatedBy", [f"{_TWO}#Q"], "Person"),
        ("createdBy", [f"{_TWO}#Q"], "SoftwareAgent"),
        ("createdUsing", [f"{_TWO}#Q"], "Tool"),
        ("suppliedBy", f"{_TWO}#Elsewhere", "software_Package"),
    ],
)
def test_a_reference_to_the_right_type_or_to_nothing_merges(
    prop: str, value: Any, kind: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A subclass is of the type; an element that is not there has none."""
    two = fragment_graph([_element(f"{_TWO}#Q", kind)], ns=_TWO)
    text = _merge(tmp_path, _one(prop, value), two)
    spdx3.JSONLDDeserializer().read(io.BytesIO(text.encode()), spdx3.SHACLObjectSet())
    assert not _said(caplog)


def test_each_wrong_reference_is_said_in_order(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Several of one list, of one element, of two, and one an object of an
    element holds."""
    wrong = [f"{_TWO}#R", f"{_TWO}#Q"]
    energy = {"type": "ai_EnergyConsumption", "ai_trainingEnergyConsumption": wrong[:1]}
    elements = [
        _element(f"{_ONE}#2", originatedBy=wrong, suppliedBy=wrong[0]),
        _element(f"{_ONE}#1", "ai_AIPackage", ai_energyConsumption=energy),
    ]
    two = [_element(f"{_TWO}#{n}") for n in "QR"]
    with pytest.raises(FragmentMergeError, match=r"^4 reference\(s\) "):
        _merge(
            tmp_path, fragment_graph(elements, ns=_ONE), fragment_graph(two, ns=_TWO)
        )
    said = [line.split(", which")[0].split("ELEMENT=")[1] for line in _said(caplog)]
    assert said == [
        f"{_ONE}#1: ai_trainingEnergyConsumption names {_TWO}#R",
        f"{_ONE}#2: originatedBy names {_TWO}#Q",
        f"{_ONE}#2: originatedBy names {_TWO}#R",
        f"{_ONE}#2: suppliedBy names {_TWO}#R",
    ]


def _graph(ns: str, objects: list[dict[str, Any]]) -> dict[str, Any]:
    """The fragment of *objects*, some of which are no elements."""
    graph = fragment_graph([o for o in objects if "spdxId" in o], ns=ns)
    graph["@graph"] += [o for o in objects if "spdxId" not in o]
    return graph


_HASH = {"type": "Hash", "algorithm": "sha256", "hashValue": "a" * 64}
_INFO = {
    "type": "CreationInfo",
    "@id": f"{_TWO}#CI",
    "specVersion": "3.0.1",
    "created": "2026-01-01T00:00:00Z",
    "createdBy": [f"{_ONE}#P"],
}
_BAD_INFO = "createdBy names https://example.org/one#P, which is of the type "


@pytest.mark.parametrize(
    ("one", "two", "said"),
    [
        pytest.param(
            [_element(f"{_ONE}#P", suppliedBy=f"{_TWO}#H")],
            [_element(f"{_TWO}#Q", verifiedUsing=[{**_HASH, "@id": f"{_TWO}#H"}])],
            f"{_ONE}#P: suppliedBy names {_TWO}#H, which is of the type Hash,",
            id="an-object-held-inline",
        ),
        pytest.param(
            [_element(f"{_ONE}#P", creationInfo=f"{_TWO}#CI")],
            [_INFO, _element(f"{_TWO}#Q")],
            f"{_ONE}#P: {_BAD_INFO}software_Package,",
            id="in-an-object-had-by-id",
        ),
        pytest.param(
            [_element(f"{_ONE}#P")],
            [_INFO, _element(f"{_TWO}#Q")],
            f"{_TWO}#CI: {_BAD_INFO}software_Package,",
            id="in-an-object-of-no-element",
        ),
        pytest.param(
            [_element(f"{_ONE}#P", suppliedBy=f"{_TWO}#V")],
            [{"type": "https://x.org/T9", "@id": f"{_TWO}#V"}],
            f"{_ONE}#P: suppliedBy names {_TWO}#V, which is of the type "
            "https://x.org/T9,",
            id="a-custom-type",
        ),
        pytest.param(
            [_element(f"{_ONE}#P", originatedBy=[f"{_TWO}#Q", f"{_TWO}#Q"])],
            [_element(f"{_TWO}#Q")],
            f"{_ONE}#P: originatedBy names {_TWO}#Q, which",
            id="twice-in-a-list",
        ),
        pytest.param(
            [
                _element(f"{_ONE}#{n}", extension=[f"{_ONE}#E"])
                for n in ("P3", "P1", "P2")
            ]
            + [
                {
                    "type": "extension_CdxPropertiesExtension",
                    "@id": f"{_ONE}#E",
                    "extension_cdxProperty": [f"{_TWO}#Q"],
                }
            ],
            [_element(f"{_TWO}#Q")],
            f"{_ONE}#P1: extension_cdxProperty names {_TWO}#Q, which",
            id="in-an-object-of-three-elements",
        ),
    ],
)
def test_a_wrong_reference_is_found_wherever_it_is_and_said_once(
    one: list[dict[str, Any]],
    two: list[dict[str, Any]],
    said: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with pytest.raises(FragmentMergeError, match=r"^1 reference\(s\) "):
        _merge(tmp_path, _graph(_ONE, one), _graph(_TWO, two))
    (line,) = _said(caplog)
    assert f"ELEMENT={said}" in line


def test_a_reference_is_that_of_the_element_that_has_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Not of one that names the element; a reference to nothing is another
    check's; and of an element held inline the id is what is written."""
    exporter = Spdx3JsonExporter()
    package = spdx3.software_Package
    for element in (
        package(spdxId="urn:t#Q"),
        package(spdxId="urn:t#P", originatedBy=["urn:t#none"], suppliedBy="urn:t#Q"),
        spdx3.Relationship(spdxId="urn:t#A", from_="urn:t#P"),
        package(spdxId="urn:t#B", suppliedBy=spdx3.Organization(spdxId="urn:t#Q")),
    ):
        exporter.object_set.add(element)
    with pytest.raises(FragmentMergeError, match=r"^2 reference\(s\) "):
        raise_on_reference_types(exporter)
    assert [line.split(" names ")[0] for line in _said(caplog)] == [
        "Merge: ELEMENT=urn:t#B: suppliedBy",
        "Merge: ELEMENT=urn:t#P: suppliedBy",
    ]


def test_a_type_name_is_no_id(tmp_path: Path) -> None:
    """The hash has no id, so a reference spelt ``Hash`` does not name it."""
    package = _element(f"{_ONE}#P", suppliedBy="Hash", verifiedUsing=[_HASH])
    assert '"suppliedBy": "Hash"' in _merge(tmp_path, _graph(_ONE, [package]))


@pytest.mark.parametrize("prop", ["creationInfo", "suppliedBy"])
def test_a_creation_info_the_writer_folds(
    prop: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """It is written once with its equal, and ``creationInfo`` follows. No
    other property may name it, nor would follow: it would name nothing."""
    info = {**_INFO, "createdBy": [f"{_ONE}#A"]}
    one = _graph(_ONE, [_element(f"{_ONE}#P", **{prop: f"{_TWO}#CI"})])
    two = _graph(_TWO, [info, _element(f"{_TWO}#Q", creationInfo=f"{_TWO}#CI")])
    if prop == "suppliedBy":
        with pytest.raises(FragmentMergeError, match=r"^1 reference\(s\) "):
            _merge(tmp_path, one, two)
        assert "which is of the type CreationInfo, not Agent" in _said(caplog)[0]
        return
    graph = json.loads(_merge(tmp_path, one, two))["@graph"]
    infos = {e["@id"]: e for e in graph if e["type"] == "CreationInfo"}
    (package,) = [e for e in graph if e.get("spdxId") == f"{_ONE}#P"]
    assert infos[package["creationInfo"]]["createdBy"] == [f"{_ONE}#A"]
    assert len([i for i in infos.values() if i["createdBy"] == [f"{_ONE}#A"]]) == 1


@pytest.mark.parametrize("order", list(itertools.permutations(range(3))))
def test_the_object_of_an_id_that_is_of_the_type_is_the_one_meant(
    order: tuple[int, ...], tmp_path: Path
) -> None:
    """The creation info of that id is folded into its equal, so the SBOM has
    the hash alone under it."""
    info = {**_INFO, "@id": "urn:x", "createdBy": [f"{_ONE}#A"]}
    graphs = [
        _graph(_ONE, [_element(f"{_ONE}#P", verifiedUsing=["urn:x"])]),
        _graph(_TWO, [{**_HASH, "@id": "urn:x"}]),
        _graph("urn:three", [info]),
    ]
    text = _merge(tmp_path, *(graphs[number] for number in order))
    spdx3.JSONLDDeserializer().read(io.BytesIO(text.encode()), spdx3.SHACLObjectSet())
    assert [e["type"] for e in json.loads(text)["@graph"] if e.get("@id") == "urn:x"]


@pytest.mark.parametrize("ident", [{}, {"@id": "_:unused"}])
def test_a_creation_info_that_is_not_written_is_not_searched(
    ident: dict[str, str], tmp_path: Path
) -> None:
    info = {key: value for key, value in _INFO.items() if key != "@id"}
    two = _graph(_TWO, [{**info, **ident}, _element(f"{_TWO}#Q")])
    one = _graph(_ONE, [_element(f"{_ONE}#P")])
    assert _INFO["createdBy"] == [f"{_ONE}#P"]  # a package
    assert f'"createdBy": ["{_ONE}#P"]' not in _merge(tmp_path, one, two)


def test_a_custom_licence_id_that_maps_to_nothing_is_kept(tmp_path: Path) -> None:
    """``value`` of a ``DictionaryEntry`` is optional."""
    kind = "simplelicensing_LicenseExpression"
    entry = {"type": "DictionaryEntry", "key": "LicenseRef-x"}
    more = {
        "simplelicensing_licenseExpression": "LicenseRef-x",
        "simplelicensing_customIdToUri": [entry],
    }
    found = _merge(tmp_path, _graph(_ONE, [_element(f"{_ONE}#L", kind, **more)]))
    assert '"key": "LicenseRef-x"' in found


def test_the_objects_of_one_id_are_searched_alike_on_every_run(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The document is a set: of a package and hashes under one id the package
    is named; of two creation infos of one id both are looked in."""
    exporter = Spdx3JsonExporter()
    for number in range(20):
        ident = f"urn:t#{number:02}"
        for digit in "ab":
            twin: Any = spdx3.Hash(
                algorithm=spdx3.HashAlgorithm.sha256, hashValue=digit
            )
            twin._id = ident  # pylint: disable=protected-access
            exporter.object_set.add(twin)
        exporter.object_set.add(spdx3.software_Package(spdxId=ident))
        note = spdx3.Annotation(spdxId=f"urn:t#N{number:02}", subject=ident)
        exporter.object_set.add(note)
    for wrong in ("urn:t#00", "urn:t#01"):
        info: Any = spdx3.CreationInfo(createdBy=[wrong])
        info._id = "urn:t#CI"  # pylint: disable=protected-access
        exporter.object_set.add(info)
    exporter.object_set.add(spdx3.Bom(spdxId="urn:t#B", creationInfo="urn:t#CI"))
    with pytest.raises(FragmentMergeError, match=r"^2 reference\(s\) "):
        raise_on_reference_types(exporter)
    assert [line.split(", which")[0] for line in _said(caplog)] == [
        f"Merge: ELEMENT=urn:t#B: createdBy names urn:t#0{n}" for n in "01"
    ]


@pytest.mark.parametrize("surface", ["merge", "project"])
def test_each_command_says_it_and_writes_nothing(
    surface: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = tmp_path / "out.spdx3.json"
    toml = '\n[tool.pitloom.fragment]\nfiles = ["0.json", "1.json"]\n'
    folder = demo_project(tmp_path, toml)
    two = fragment_graph([_element(f"{_TWO}#Q")], ns=_TWO)
    for number, graph in enumerate((_one("suppliedBy", f"{_TWO}#Q"), two)):
        target = folder if surface == "project" else folder / "in"
        write_fragment(target / f"{number}.json", graph)
    argv = {
        "merge": ["merge", str(folder / "in")],
        "project": ["project", str(folder), "--offline"],
    }
    monkeypatch.setattr("sys.argv", ["loom", *argv[surface], "-o", str(out)])
    assert __main__.main() == 1
    lines = capsys.readouterr().err.splitlines()
    coded = [line.split(":")[0] for line in lines if line.endswith(f" [{_CODE}]")]
    assert coded == ["WARNING", "ERROR"]
    assert not out.exists()


def test_the_types_are_those_of_the_bindings() -> None:
    """Each property of the bindings that names an object, by asking each class
    which objects it takes: none is missing, none differs."""
    classes = [
        c
        for _, c in inspect.getmembers(spdx3, inspect.isclass)
        if issubclass(c, spdx3.SHACLObject) and not c.IS_ABSTRACT
    ]
    found: dict[str, set[type]] = {}
    for holder in classes:
        for name in {k[0] for k in holder().property_keys() if k[0]}:
            taken = {c for c in classes if _takes(holder, name, c)}
            if taken:
                assert found.setdefault(name, taken) == taken, name
    assert found == {
        name: {c for c in classes if issubclass(c, wanted)}
        for name, wanted in REFERENCE_TYPES.items()
    }


def _takes(holder: type, name: str, kind: type) -> bool:
    """Whether the property *name* of *holder* accepts an object of *kind*."""
    held, one = holder(), kind()
    for value in ([one], one):
        try:
            setattr(held, name, value)
        except (TypeError, ValueError, AttributeError):
            continue
        return True
    return False
