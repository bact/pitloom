# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the validators of an SBOM and of a claim record do not see.

Each test names a gap as it is today: a library or a model that closes one
fails its test, and the page to change is
``working-docs/implementation/validator-limits.md``.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import copy
import json
import urllib.request
from pathlib import Path
from typing import Any, NoReturn

import pytest
import spdx3_validate
from jsonschema import Draft202012Validator
from referencing import Registry
from referencing.exceptions import Unresolvable

from tests._docs_scan import REPO_ROOT
from tests._spdx3_validate import SPDX_MODEL_DIR, spdx3_errors

pytestmark = pytest.mark.platform  # it writes and reads files

# --- jsonschema -----------------------------------------------------------


def _accepts(schema: dict[str, Any], value: object) -> bool:
    Draft202012Validator.check_schema(schema)
    return bool(Draft202012Validator(schema).is_valid(value))


def test_format_is_checked_only_with_a_format_checker() -> None:
    schema = {"type": "string", "format": "ipv4"}
    assert _accepts(schema, "nonsense")
    checker = Draft202012Validator.FORMAT_CHECKER
    checked = Draft202012Validator(schema, format_checker=checker)
    assert not checked.is_valid("nonsense")


def test_a_misspelt_keyword_is_ignored_and_passes_check_schema() -> None:
    assert _accepts({"type": "object", "requried": ["a"]}, {})


def test_a_whole_float_is_an_integer() -> None:
    assert _accepts({"type": "integer"}, json.loads("1.0"))


@pytest.mark.parametrize(
    ("text", "read"),
    [
        ('{"a": "bad", "a": 1}', {"a": 1}),  # the first value is gone
        ('{"a": 1e400}', {"a": float("inf")}),
        ('{"a": 9007199254740993.0}', {"a": 9007199254740992.0}),
    ],
    ids=["duplicate-key", "overflow", "precision"],
)
def test_what_parsing_changes_is_never_validated(
    text: str, read: dict[str, object]
) -> None:
    value = json.loads(text)
    assert value == read
    assert _accepts({"properties": {"a": {"type": "number"}}}, value)


def test_nan_which_is_not_json_is_a_number() -> None:
    assert _accepts({"type": "number"}, json.loads("NaN"))


def test_a_remote_ref_is_fetched_unless_a_registry_of_our_own_is_given(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With no *registry* the library fetches it (deprecated); an empty one
    stops that."""
    address = "https://example.invalid/schema.json"
    asked: list[str] = []

    def fetch(request: urllib.request.Request) -> NoReturn:
        asked.append(request.full_url)
        raise OSError("no network in a test")

    # jsonschema imports the name from the module as it fetches.
    monkeypatch.setattr(urllib.request, "urlopen", fetch)
    schema = {"$ref": address}
    for validator, fetched in (
        (Draft202012Validator(schema), [address]),
        (Draft202012Validator(schema, registry=Registry()), []),
    ):
        asked.clear()
        with pytest.raises(Exception) as raised:
            validator.is_valid(1)
        assert isinstance(raised.value, Unresolvable) or isinstance(
            raised.value.__cause__, Unresolvable
        )
        assert asked == fetched


def test_the_published_schemas_refer_only_to_themselves() -> None:
    refs: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            refs.extend(v for k, v in node.items() if k == "$ref")
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for path in (REPO_ROOT / "docs" / "provenance").rglob("schema.json"):
        walk(json.loads(path.read_bytes()))
    assert refs and all(ref.startswith("#/") for ref in refs)


# --- spdx3-validate: SPDX 3.0.1 JSON Schema and SHACL -----------------------

_NS = "urn:x:"
_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"


def _element(kind: str, local: str, **fields: Any) -> dict[str, Any]:
    return {"type": kind, "spdxId": _NS + local, "creationInfo": "_:c", **fields}


def _graph(created: str = "2026-01-01T00:00:00Z") -> list[dict[str, Any]]:
    info = {
        "type": "CreationInfo",
        "@id": "_:c",
        "specVersion": "3.0.1",
        "created": created,
        "createdBy": [_NS + "person"],
    }
    return [
        info,
        _element("Person", "person", name="P"),
        _element("Tool", "tool", name="T"),
        _element("software_Package", "pkg", name="p"),
        _element("software_Package", "pkg2", name="q"),
        _element(
            "simplelicensing_SimpleLicensingText",
            "text",
            simplelicensing_licenseText="x",
        ),
    ]


def _relationship(kind: str, origin: str, target: str) -> dict[str, Any]:
    to = target if target.startswith("_:") else _NS + target
    return _element(
        "Relationship", "r", relationshipType=kind, **{"from": _NS + origin}, to=[to]
    )


def _write(path: Path, graph: list[dict[str, Any]]) -> Path:
    path.write_text(
        json.dumps({"@context": _CONTEXT, "@graph": graph}), encoding="utf-8"
    )
    return path


def _kinds(path: Path, graph: list[dict[str, Any]]) -> set[str]:
    """Which half refused the document *graph*: empty when accepted."""
    errors = spdx3_errors(_write(path, graph))
    return {line.split("[", 1)[1].split("]", 1)[0] for line in errors}


@pytest.mark.parametrize(
    ("kind", "origin", "target"),
    [
        ("hasDeclaredLicense", "pkg", "text"),
        ("hasDeclaredLicense", "pkg", "pkg2"),
        ("hasDeclaredLicense", "pkg", "tool"),
        ("hasDeclaredLicense", "tool", "text"),
        ("hasConcludedLicense", "pkg", "pkg2"),
        ("trainedOn", "pkg", "pkg2"),
        ("hasDataFile", "pkg", "person"),
        ("availableFrom", "pkg", "pkg2"),
        ("publishedBy", "pkg", "pkg2"),
        ("hasInput", "pkg", "pkg2"),
    ],
)
def test_the_end_types_of_a_relationship_type_are_not_checked(
    tmp_path: Path, kind: str, origin: str, target: str
) -> None:
    graph = [*_graph(), _relationship(kind, origin, target)]
    assert _kinds(tmp_path / "s.spdx3.json", graph) == set()


@pytest.mark.parametrize(
    "change",
    [
        lambda g: g[3].update(suppliedBy=_NS + "tool"),
        lambda g: g[3].update(originatedBy=[_NS + "pkg2"]),
        lambda g: g.append(_relationship("contains", "pkg", "_:c")),
        lambda g: g.append(_relationship("contains", "pkg", "nowhere")),
    ],
    ids=[
        "supplied-by-a-tool",
        "originated-by-a-package",
        "to-creation-info",
        "unknown",
    ],
)
def test_the_type_of_a_property_is_checked_by_shacl_alone(
    tmp_path: Path, change: Any
) -> None:
    """What the JSON Schema half misses: an id is a string to it."""
    graph = _graph()
    change(graph)
    assert _kinds(tmp_path / "s.spdx3.json", graph) == {"shacl"}


def test_an_unknown_property_is_refused_by_the_schema_alone(tmp_path: Path) -> None:
    """What SHACL misses: the context gives the key no meaning."""
    graph = _graph()
    graph[3]["bogusProperty"] = "x"
    assert _kinds(tmp_path / "s.spdx3.json", graph) == {"schema"}


def test_an_imported_id_has_no_type(tmp_path: Path) -> None:
    graph = [
        *_graph(),
        _relationship("contains", "pkg", "nowhere"),
        _element(
            "SpdxDocument",
            "doc",
            rootElement=[_NS + "pkg"],
            element=[_NS + "pkg"],
            **{"import": [{"type": "ExternalMap", "externalSpdxId": _NS + "nowhere"}]},
        ),
    ]
    assert _kinds(tmp_path / "s.spdx3.json", graph) == set()


@pytest.mark.parametrize("key", ["statement", "comment"])
def test_a_record_in_a_text_property_is_opaque(tmp_path: Path, key: str) -> None:
    record = '{"schema":"no such record",'
    note = _element(
        "Annotation",
        "a",
        annotationType="other",
        subject=_NS + "pkg",
        **{"statement": "x", key: record},
    )
    assert _kinds(tmp_path / "s.spdx3.json", [*_graph(), note]) == set()


def test_the_merged_check_fails_two_valid_sboms(tmp_path: Path) -> None:
    """Blank nodes of the two files join by their label."""
    first = _write(tmp_path / "a.spdx3.json", _graph())
    later = copy.deepcopy(_graph("2026-01-02T00:00:00Z"))
    for element in later[1:]:
        element["spdxId"] += "-b"
    later[0]["createdBy"] = [_NS + "person-b"]
    second = _write(tmp_path / "b.spdx3.json", later)
    assert spdx3_errors(first) == spdx3_errors(second) == []
    result = spdx3_validate.validate(
        [str(first), str(second)], check_merged=True, model_dir=str(SPDX_MODEL_DIR)
    )
    assert {error.source for error in result.errors} == {"(merged)"}
