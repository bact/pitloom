# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The display text of a fragment is escaped before the fragment is folded:
the same text raw in one input and escaped in another is one value (no
rename, conflict, second entry or second agent, in either order), no fold
puts a raw control back, each fragment element is named once, and a
credential behind a control is still refused.

See also: tests/test_display_escape_merge_surfaces.py (each surface, with
a real ``loom.run``), test_display_text_drift.py (the properties escaped).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text_elements import (
    escape_fragment_display_text,
)
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.config import FragmentConfig
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.untrusted_text import escape_display_controls_in_iri
from pitloom.export.spdx3_json import Spdx3JsonExporter, sha256_hash
from pitloom.messages import code_of
from tests._assembling import build_model
from tests._author_routes import CREATED
from tests._license_graph import fragment_graph, write_fragment

pytestmark = pytest.mark.platform

_RLO = "\u202e"
_ZWSP = "\u200b"
_SHOWN = "\\u202e"
_NS = "https://spdx.org/spdxdocs/base"
_MODEL = f"{_NS}#M"
_DIGEST = "ab" * 32
_ESCAPED = "invisible or bidi control characters written as \\uXXXX in "


def _base(**fields: Any) -> Spdx3JsonExporter:
    """The base document: a model as a build writes it (escaped)."""
    ci = spdx3.CreationInfo(
        specVersion="3.0.1",
        created=datetime(2026, 1, 1, tzinfo=timezone.utc),
        createdBy=[f"{_NS}#A"],
    )
    exporter = Spdx3JsonExporter()
    exporter.add_document(spdx3.SpdxDocument(spdxId=_NS, creationInfo=ci))
    exporter.add_agent(spdx3.Agent(spdxId=f"{_NS}#A", name="A", creationInfo=ci))
    model = spdx3.ai_AIPackage(spdxId=_MODEL, creationInfo=ci, **fields)
    model.verifiedUsing = [sha256_hash(_DIGEST)]
    exporter.add_package(model)
    return exporter


def _model(**fields: Any) -> dict[str, Any]:
    """The base's model as a fragment restates it (same id and digest)."""
    return {
        "type": "ai_AIPackage",
        "spdxId": _MODEL,
        "verifiedUsing": [
            {"type": "Hash", "algorithm": "sha256", "hashValue": _DIGEST}
        ],
        **fields,
    }


def _entry(key: str, value: str) -> dict[str, str]:
    return {"type": "DictionaryEntry", "key": key, "value": value}


def _merge(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    exporter: Spdx3JsonExporter,
    *fragments: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Merge one fragment per *fragments* (its elements) into *exporter*;
    return the merged graph and the ``Merge:`` lines said, less the
    prefix."""
    configs = []
    for n, elements in enumerate(fragments):
        path = f"f{n}.spdx3.json"
        write_fragment(tmp_path / path, fragment_graph(elements))
        configs.append(FragmentConfig(path=path))
    caplog.clear()
    with caplog.at_level(logging.INFO):
        merge_fragments(tmp_path, configs, exporter)
    merged = exporter.to_json()
    graph: list[dict[str, Any]] = json.loads(merged)["@graph"]
    lines = [
        r.getMessage().removeprefix("Merge: ")
        for r in caplog.records
        if r.getMessage().startswith("Merge: ")
    ]
    return graph, lines


def _one(graph: list[dict[str, Any]], kind: str = "ai_AIPackage") -> dict[str, Any]:
    (element,) = (e for e in graph if e["type"] == kind)
    return element


def _said(n: int, spdx_id: str, *properties: str) -> str:
    """The ``text-unsafe`` line for fragment *n*'s element *spdx_id*."""
    return f"ELEMENT={spdx_id} FILE=f{n}.spdx3.json: {_ESCAPED}" + ", ".join(properties)


def test_the_same_text_raw_is_no_rename_no_conflict_and_no_second_entry(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Each escape the build uses: text, a URL's percent-encoding (in a
    scalar and in two lists of entries) and JSON."""
    url = f"https://h.example/{_RLO}x"
    shown_url = escape_display_controls_in_iri(url)
    base = _base(
        name=f"n{_SHOWN}m",
        description=f"d{_SHOWN}",
        comment=f"c{_SHOWN}",
        ai_domain=[f"a{_SHOWN}"],
        ai_hyperparameter=[spdx3.DictionaryEntry(key=f"k{_SHOWN}", value="1")],
        software_downloadLocation=shown_url,
        ai_informationAboutApplication=json.dumps({"k": f"v{_SHOWN}"}),
        externalRef=[
            spdx3.ExternalRef(
                externalRefType=spdx3.ExternalRefType.other, locator=[shown_url]
            )
        ],
        externalIdentifier=[
            spdx3.ExternalIdentifier(
                externalIdentifierType=spdx3.ExternalIdentifierType.other,
                identifier=f"i{_SHOWN}",
                identifierLocator=[shown_url],
            )
        ],
    )
    raw = _model(
        name=f"n{_RLO}m",
        description=f"d{_RLO}",
        comment=f"c{_RLO}",
        ai_domain=[f"a{_RLO}"],
        ai_hyperparameter=[_entry(f"k{_RLO}", "1")],
        software_downloadLocation=url,
        ai_informationAboutApplication=json.dumps(
            {"k": f"v{_RLO}"}, ensure_ascii=False
        ),
        externalRef=[
            {"type": "ExternalRef", "externalRefType": "other", "locator": [url]}
        ],
        externalIdentifier=[
            {
                "type": "ExternalIdentifier",
                "externalIdentifierType": "other",
                "identifier": f"i{_RLO}",
                "identifierLocator": [url],
            }
        ],
    )
    before = json.loads(base.to_json())["@graph"]
    graph, lines = _merge(tmp_path, caplog, base, [raw])
    # nothing but the escape is said, and the model is as the base wrote it
    assert lines == [
        _said(
            0,
            _MODEL,
            "ai_domain",
            "ai_hyperparameter",
            "ai_informationAboutApplication",
            "comment",
            "description",
            "externalIdentifier",
            "externalRef",
            "name",
            "software_downloadLocation",
        )
    ]
    assert _one(graph) == _one(before)
    assert _RLO not in json.dumps(graph, ensure_ascii=False)


def test_what_only_the_fragment_holds_is_escaped_and_said_per_fragment(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    base = _base(
        name="m",
        ai_domain=[f"a{_SHOWN}"],
        ai_hyperparameter=[spdx3.DictionaryEntry(key=f"k{_SHOWN}", value="1")],
    )
    raw = _model(
        name="m",
        summary=f"s{_RLO}",
        ai_domain=[f"a{_RLO}", f"b{_RLO}"],
        ai_hyperparameter=[_entry(f"k{_RLO}", "2"), _entry(f"j{_RLO}", "3")],
    )
    graph, lines = _merge(tmp_path, caplog, base, [raw], [raw])
    model = _one(graph)
    assert model["summary"] == f"s{_SHOWN}"
    assert model["ai_domain"] == [f"a{_SHOWN}", f"b{_SHOWN}"]
    assert model["ai_hyperparameter"] == [
        _entry(f"k{_SHOWN}", "1"),
        _entry(f"j{_SHOWN}", "3"),
    ]
    # the value that differs is a conflict under the one key, per fragment
    conflict = (
        f"ELEMENT={_MODEL}: ai_hyperparameter key 'k\\\\u202e' differs; "
        "kept '1', dropped '2'"
    )
    properties = ("ai_domain", "ai_hyperparameter", "summary")  # said as read
    assert lines == [
        _said(0, _MODEL, *properties),
        _said(1, _MODEL, *properties),
        conflict,
        conflict,
    ]


@pytest.mark.parametrize(
    "over", ["1", "[" * 600 + "]" * 600, "9" * 5000], ids=["read", "deep", "digits"]
)
def test_a_control_written_as_a_json_escape_is_escaped_past_a_parser_limit(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, over: str
) -> None:
    text = r'{"a":"\u001b[31m \\u001b \u202E","n":' + over + "}"
    held = _model(ai_informationAboutApplication=text)
    graph, lines = _merge(tmp_path, caplog, _base(), [held])
    shown = _one(graph)["ai_informationAboutApplication"]
    assert shown.startswith(r'{"a":"\\u001b[31m \\u001b \\u202e","n":')
    said = [line for line in lines if _ESCAPED in line]
    assert said == [_said(0, _MODEL, "ai_informationAboutApplication")]


@pytest.mark.parametrize("raw_first", [True, False], ids=["raw-first", "raw-last"])
def test_one_name_raw_and_escaped_is_one_name_in_either_order(
    raw_first: bool, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    names = [f"x{_RLO}", f"x{_SHOWN}"]
    first, second = names if raw_first else reversed(names)
    graph, lines = _merge(
        tmp_path, caplog, _base(name="m"), [_model(name=first)], [_model(name=second)]
    )
    assert _one(graph)["name"] == f"x{_SHOWN}"
    assert lines[-1].startswith("ELEMENT=") and "name replaced by the one" in lines[-1]
    assert lines[:-1] == [_said(0 if raw_first else 1, _MODEL, "name")]


def _agent(spdx_id: str, name: str) -> dict[str, Any]:
    return {"type": "Agent", "spdxId": spdx_id, "name": name}


@pytest.mark.parametrize("raw_first", [True, False], ids=["raw-first", "raw-last"])
def test_an_agent_raw_and_escaped_is_one_escaped_agent_in_either_order(
    raw_first: bool, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Structural unification compares the two exactly, both escaped: the
    raw spelling never wins, whichever fragment comes first."""
    raw = [_agent("urn:f#raw", f"Au{_RLO}thor")]
    shown = [_agent("urn:g#shown", f"Au{_SHOWN}thor")]
    fragments = (raw, shown) if raw_first else (shown, raw)
    graph, lines = _merge(tmp_path, caplog, _base(name="m"), *fragments)
    names = [e["name"] for e in graph if e["type"] == "Agent" and e["name"] != "A"]
    assert names == [f"Au{_SHOWN}thor"]
    assert lines == [_said(0 if raw_first else 1, "urn:f#raw", "name")]


def test_a_licence_text_raw_and_escaped_is_one_licence_with_no_base(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def text(spdx_id: str, value: str) -> list[dict[str, Any]]:
        return [
            {
                "type": "simplelicensing_SimpleLicensingText",
                "spdxId": spdx_id,
                "simplelicensing_licenseText": value,
            }
        ]

    graph, lines = _merge(
        tmp_path,
        caplog,
        Spdx3JsonExporter(),
        text("urn:f#t", f"My{_RLO}Lic"),
        text("urn:g#t", f"My{_SHOWN}Lic"),
    )
    kept = _one(graph, "simplelicensing_SimpleLicensingText")
    assert kept["simplelicensing_licenseText"] == f"My{_SHOWN}Lic"
    assert lines == [_said(0, "urn:f#t", "simplelicensing_licenseText")]


def test_text_of_another_type_is_compared_as_it_stands(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A ``software_Package`` is not escaped, so a control and the six
    characters of its escape are two names: the conflict is said."""

    def package(name: str) -> list[dict[str, Any]]:
        return [{"type": "software_Package", "spdxId": "urn:f#p", "name": name}]

    graph, lines = _merge(
        tmp_path,
        caplog,
        Spdx3JsonExporter(),
        package(f"req{_ZWSP}uests"),
        package("req\\u200buests"),
    )
    assert _one(graph, "software_Package")["name"] == f"req{_ZWSP}uests"
    (line,) = lines
    assert line.startswith("ELEMENT=urn:f#p: name differs; kept ")


def test_each_element_of_an_escaped_type_is_said_once_in_id_order(
    caplog: pytest.LogCaptureFixture,
) -> None:
    model = spdx3.ai_AIPackage(spdxId="urn:x#b", name=f"m{_RLO}", summary=f"s{_RLO}")
    dataset = spdx3.dataset_DatasetPackage(spdxId="urn:x#a", description=f"d{_RLO}")
    tool = spdx3.Tool(spdxId="urn:x#t", name=f"t{_RLO}")
    person = spdx3.Person(spdxId="urn:x#p", name=f"p{_RLO}")
    relationship = spdx3.Relationship(spdxId="urn:x#r", comment=f"c{_RLO}")
    clean = spdx3.ai_AIPackage(spdxId="urn:x#c", name="m")
    stamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
    shared = spdx3.CreationInfo(created=stamp, comment=f"i{_RLO}")
    package = spdx3.software_Package(
        spdxId="urn:x#d", name=f"p{_RLO}", creationInfo=shared
    )
    file = spdx3.software_File(spdxId="urn:x#f", name=f"f{_RLO}", creationInfo=shared)
    tool.creationInfo = spdx3.CreationInfo(created=stamp, comment=f"j{_RLO}")
    held_by_id = spdx3.software_Package(spdxId="urn:x#g", creationInfo="_:ci")
    objects: list[spdx3.SHACLObject] = [model, dataset, tool, person, relationship]
    objects += [clean, package, file, held_by_id, shared]
    with caplog.at_level(logging.WARNING):
        escape_fragment_display_text(reversed(objects), "f.json")
    assert (model.name, model.summary) == (f"m{_SHOWN}", f"s{_SHOWN}")
    assert dataset.description == f"d{_SHOWN}"
    assert (tool.name, person.name) == (f"t{_SHOWN}", f"p{_SHOWN}")
    assert relationship.comment == f"c{_SHOWN}"
    assert (package.name, file.name) == (f"p{_RLO}", f"f{_RLO}")
    # the creation information of every element, said for the first one
    assert (shared.comment, tool.creationInfo.comment) == (f"i{_SHOWN}", f"j{_SHOWN}")
    said = [
        ("urn:x#a", "description"),
        ("urn:x#b", "name, summary"),
        ("urn:x#d", "creationInfo"),
        ("urn:x#p", "name"),
        ("urn:x#r", "comment"),
        ("urn:x#t", "creationInfo, name"),
    ]
    assert [r.getMessage() for r in caplog.records] == [
        f"Merge: ELEMENT={spdx_id} FILE=f.json: {_ESCAPED}{properties}"
        for spdx_id, properties in said
    ]
    caplog.clear()
    escape_fragment_display_text(objects, "f.json")  # nothing left: said once
    assert not caplog.records


def test_a_fragment_left_out_is_not_said_to_be_escaped(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """One that is the base's own document is skipped before anything of
    it is changed."""
    own = {"type": "SpdxDocument", "spdxId": _NS}
    person = {"type": "Person", "spdxId": "urn:f#p", "name": f"p{_RLO}"}
    graph, _ = _merge(tmp_path, caplog, _base(name="m"), [own, person])
    assert not [e for e in graph if e.get("spdxId") == "urn:f#p"]  # left out
    said = [r.getMessage() for r in caplog.records]
    assert [m for m in said if "document being merged into" in m]
    assert not [m for m in said if " written as " in m]


# -- a credential behind a control, through the merge ---------------------------

_SECRET = "S3CRET"
#: A value a client reads as a credential once the control is dropped, by
#: the escape the merge writes it with: as text, percent-encoded, in JSON.
_HIDDEN: dict[str, dict[str, Any]] = {
    "text": {
        "externalIdentifier": [
            {
                "type": "ExternalIdentifier",
                "externalIdentifierType": "other",
                "identifier": f"https://h.example/x?to{_ZWSP}ken={_SECRET}",
            }
        ]
    },
    "text-scheme": {
        "externalIdentifier": [
            {
                "type": "ExternalIdentifier",
                "externalIdentifierType": "other",
                "identifier": f"https:{_ZWSP}//u:{_SECRET}@h.example",
            }
        ]
    },
    "text-bidi": {
        "externalIdentifier": [
            {
                "type": "ExternalIdentifier",
                "externalIdentifierType": "other",
                "identifier": f"https://h.example/x?to{_RLO}ken={_SECRET}",
            }
        ]
    },
    "percent": {
        "software_downloadLocation": f"https://h.example/x?to{_ZWSP}ken={_SECRET}"
    },
    "percent-list": {
        "externalRef": [
            {
                "type": "ExternalRef",
                "externalRefType": "other",
                "locator": [f"{_ZWSP}https://u:{_SECRET}@h.example/x"],
            }
        ]
    },
}


@pytest.mark.parametrize("hidden", sorted(_HIDDEN))
def test_a_credential_behind_a_control_in_a_fragment_is_refused(
    hidden: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    exporter = _base(name="m")
    write_fragment(
        tmp_path / "f.spdx3.json", fragment_graph([_model(name="m", **_HIDDEN[hidden])])
    )
    with caplog.at_level(logging.INFO):
        merge_fragments(tmp_path, [FragmentConfig(path="f.spdx3.json")], exporter)
        # not vacuous: the merge escaped the value the check then reads
        assert [r for r in caplog.records if " written as " in r.getMessage()]
        assert _ZWSP not in exporter.to_json() and _RLO not in exporter.to_json()
        with pytest.raises(ValueError) as caught:
            exporter.to_json(credentials=CredentialPolicy(refuse=True))
    assert code_of(caught.value) == "credentials-unsafe/refused"
    assert _SECRET not in caplog.text + str(caught.value)


@pytest.mark.parametrize(
    "fields",
    [
        {"doi": f"https://h.example/x?to{_ZWSP}ken={_SECRET}"},
        {"url": f"https://h.example/x?to{_ZWSP}ken={_SECRET}"},
        {"arxiv_ids": [f"https:{_ZWSP}//u:{_SECRET}@h.example/x"]},
    ],
    ids=["text", "percent", "percent-scheme"],
)
def test_a_credential_behind_a_control_is_refused_on_the_build_route_too(
    fields: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        sbom = build_model(AiModelMetadata(name="m", **fields), CREATED)
        assert [r for r in caplog.records if " written as " in r.getMessage()]
        with pytest.raises(ValueError) as caught:
            sbom.to_json(credentials=CredentialPolicy(refuse=True))
    assert code_of(caught.value) == "credentials-unsafe/refused"
    assert _SECRET not in caplog.text + str(caught.value)
