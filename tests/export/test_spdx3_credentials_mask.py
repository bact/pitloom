# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The invariants of the exporter's masking step
(:func:`pitloom.export._spdx3_credentials.mask_graph_values`), each over one
corpus: every value and prose text below in every place an SBOM states one.

See also: tests/core/test_unkept_params.py (the reading of one value) and
tests/test_credential_surfaces_masked.py (every surface).
"""

from __future__ import annotations

import copy
import inspect
import json
import logging
import re
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any

import pytest
from spdx_python_model.bindings.v3_0_1 import model as spdx_model

from pitloom.core.canonical_json import canonical_json
from pitloom.core.credential_policy import CredentialPolicy, fingerprint
from pitloom.core.models import generate_spdx_id
from pitloom.core.unkept_params import mask_unkept, mask_value
from pitloom.export._spdx3_credentials import (
    URL_FIELDS,
    Stated,
    check_graph_credentials,
    mask_graph_values,
)
from pitloom.export._spdx3_credentials._fields import (
    IDENTIFIER_READING,
    VALUE_FIELDS,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.logging_config import CODE_ATTR
from tests.core.test_unkept_params import LEFT, MASKED

_BASE = "https://bact.github.io/pitloom/provenance/"
_MASKED = "credentials-unsafe/masked"
_WEAK = "credentials-unsafe"
_WRITTEN = "credentials-unsafe/written"
_UUID = "427ac392-2e8a-53dd-99f7-c6f3177f6996"

#: Free text a value reading would cut, or that only looks like a URL's.
_PROSE = [
    "A CLI; code = parser, see https://h/x?code=S)! The rest stays.",
    "see https://h.example/m?Model Key=S ok",
    "text/html;code=abc",
    "int x;code=3; y=4;",
    "[docs](README.md#code=x) next",
    "Any questions? Contact us; zip code=90210",
    'Custom; see "https://h/x?code=S" and\nhttps://h/x?a=1&amp;code=S\nmore',
    "Metadata provenance is prose here: https://h/x?code=S | https://h/y",
    '{"u":"https://h/?a=1\\u0026code=S","v":1}',
]
_VALUES = [text for text, _ in MASKED.values()] + list(LEFT.values())
_CORPUS = [*_VALUES, *_PROSE]


def _comment(text: str) -> str:
    """*text* as a provenance comment line writes a value (its escapes)."""
    return (
        text.replace("\\", "\\\\")
        .replace("|", "\\u007c")
        .replace(";", "\\u003b")
        .replace("\n", "\\u000a")
    )


def _statements(text: str, spdx_id: str) -> dict[str, dict[str, Any]]:
    """A statement of each schema Pitloom writes, *text* in each place."""
    record = {"source": text, "written": text, "note": f"{text} | {text}"}
    return {
        "fields/2": {
            "field": {"name": record, "description": [record, record]},
            "legacy": {"license": record},
            "source_outcome": [f"Source: {text} | Outcome: used | Note: {text}"],
        },
        "fields/1": {"fields": {"software_homePage": record}},
        "conflict/1": {
            "field": "version",
            "candidates": [{"value": text, "source": "pyproject.toml"}],
        },
        "conflict/2": {
            "field": "description",
            "candidate": [{"value": text, "ref": spdx_id, "location": text}],
        },
        "enrichment/1": {
            "changes": [
                {"field": "license", "before": text, "after": text},
                {"field": f"datasets:{text}", "after": [text, 1e16, 0.5]},
            ]
        },
        "enrichment/2": {
            "field": {f"dataset.{text}": {"value": text, "source": "README.md"}}
        },
        "artifact-metadata/2": {
            "metadata": {
                "general.name": text,
                "general.description": text,
                "general.license": text,
                "general.license.link": text,
                "readme": [text],
                "size": 1,
            }
        },
        "unification/2": {"unified": [spdx_id], "fragment": [text]},
        "run/1": {"scope": {"namespace": spdx_id, "element": [spdx_id]}},
    }


def _graph(text: str) -> list[dict[str, Any]]:
    """An SBOM stating *text* everywhere, its ids made of it."""
    made = generate_spdx_id(f"Package-{text}", doc_name=text, doc_uuid=_UUID)
    given = f"https://f.example/p?code=GIVEN&x=1#{len(text)}"
    escaped = _comment(text)
    outcome = escaped.replace("\\u003b", ";")
    graph: list[dict[str, Any]] = [
        {
            "type": "software_Package",
            "spdxId": made,
            "name": text,
            "software_packageVersion": text,
            "software_homePage": text,
            "software_downloadLocation": text,
            "externalRef": [{"type": "ExternalRef", "locator": [text]}],
            "externalIdentifier": [{"identifier": text, "identifierLocator": [text]}],
            "description": text,
            "summary": text,
            "software_copyrightText": text,
            "originatedBy": [given],
            "comment": "\n".join(
                [
                    f"Metadata provenance: name: Source: {escaped} | {escaped}; "
                    f"description: Source: a.toml | Field: {escaped}",
                    f"Metadata provenance/2: version: Source: f | Written: {escaped}",
                    f"Source outcome/1: Source: {outcome} | Note: {outcome}",
                    text.replace("Metadata", "Meta"),
                ]
            ),
        },
        {"type": "software_File", "spdxId": given, "name": text},
        {
            "type": "simplelicensing_SimpleLicensingText",
            "spdxId": f"{given}-l",
            "name": text.split("\n")[0][:57] + "...",
            "simplelicensing_licenseText": text,
        },
        {
            "type": "simplelicensing_LicenseExpression",
            "spdxId": f"{given}-e",
            "name": "MIT",
            "simplelicensing_licenseExpression": "MIT",
            "simplelicensing_customIdToUri": [{"key": "a", "value": given}],
        },
        {
            "type": "Relationship",
            "spdxId": f"{given}-r",
            "from": made,
            "to": [given, made],
            "import": [{"externalSpdxId": given, "locationHint": text}],
        },
    ]
    statements = {**_statements(text, made), "x": {"u": text}, "y": {"u": given}}
    for name, statement in statements.items():
        schema = "https://elsewhere.example/1" if name in "xy" else _BASE + name
        graph.append(
            {
                "type": "Annotation",
                "spdxId": f"{made}-{name}",
                "subject": made,
                "contentType": "application/json",
                "statement": canonical_json({"schema": schema, **statement}),
            }
        )
    return graph


def _leaves(
    node: Any, at: tuple[str, ...] = ()
) -> Iterator[tuple[tuple[str, ...], Any]]:
    """Each leaf of *node* by its path; of Pitloom's statement, its own."""
    if isinstance(node, dict):
        for key, item in node.items():
            if key == "statement" and _BASE in item:
                item = json.loads(item)
            yield from _leaves(item, (*at, key))
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from _leaves(item, (*at, str(index)))
    else:
        yield at, node


def _is_id(at: tuple[str, ...]) -> bool:
    named = [key for key in at if not key.isdigit()]
    if named[-2:] == ["simplelicensing_customIdToUri", "value"]:
        return True
    if "statement" in at:
        return named[-1] in ("namespace", "element", "ref", "unified")
    return URL_FIELDS.get(named[-1]) is IDENTIFIER_READING


def _changed(text: str) -> tuple[list[Any], list[Any], Stated]:
    graph = _graph(text)
    before = list(_leaves(copy.deepcopy(graph)))
    stated = mask_graph_values(graph)
    return before, list(_leaves(graph)), stated


@pytest.mark.parametrize("text", _CORPUS)
def test_1_no_id_or_reference_is_changed(text: str) -> None:
    before, after, _ = _changed(text)
    ids = [leaf for leaf in before if _is_id(leaf[0])]
    assert len(ids) > 20 and ids == [leaf for leaf in after if _is_id(leaf[0])]


@pytest.mark.parametrize("text", _CORPUS)
def test_2_masking_a_masked_graph_changes_nothing(text: str) -> None:
    graph = _graph(text)
    first = mask_graph_values(graph)
    once = copy.deepcopy(graph)
    assert mask_graph_values(graph) == first and graph == once


@pytest.mark.parametrize("text", _CORPUS)
def test_3_each_value_is_stated_masked_and_alike(text: str) -> None:
    """The name, the id made of it, the locator and each copy of the value
    state one text; a value with another credential, the text as given."""
    graph = _graph(text)
    mask_graph_values(graph)
    package = graph[0]
    value = mask_value(text)
    assert package["name"] == package["software_packageVersion"] == value
    assert package["externalRef"][0]["locator"] == [value]
    assert package["externalIdentifier"][0]["identifier"] == value
    made = generate_spdx_id(f"Package-{value}", doc_name=value, doc_uuid=_UUID)
    assert package["spdxId"].rpartition("-")[0] == made.rpartition("-")[0]
    said = {
        json.loads(e["statement"])["schema"].removeprefix(_BASE): json.loads(
            e["statement"]
        )
        for e in graph
        if "statement" in e
    }
    assert said["fields/2"]["field"]["name"]["written"] == value
    assert said["conflict/1"]["candidates"][0]["value"] == value
    assert said["enrichment/1"]["changes"][1]["after"][0] == value
    ((key, added),) = said["enrichment/2"]["field"].items()
    assert (key, added["value"]) == (f"dataset.{value}", value)
    metadata = said["artifact-metadata/2"]["metadata"]
    assert metadata["general.name"] == metadata["general.license.link"] == value


@pytest.mark.parametrize("text", _CORPUS)
def test_4_free_text_and_paths_are_as_stated(text: str) -> None:
    """Every other string is unchanged, and a statement differs in the
    strings masked only (it parses, its numbers and keys as they were, a
    dataset's name in a key masked)."""
    before, after, _ = _changed(text)
    keys = [tuple(mask_value(key) for key in at) for at, _ in before]
    assert keys == [tuple(at) for at, _ in after]
    for (at, old), (_, new) in zip(before, after, strict=True):
        last = [key for key in at if not key.isdigit()][-1]
        if at[-1] == "comment":
            assert old.split("\n")[3:] == new.split("\n")[3:]
            assert old.count(" | ") == new.count(" | ")
            one_url = re.fullmatch(r"https?:/\S+", text)
            field = _comment(mask_value(text) if one_url else text)
            first, claims, outcome, *_ = new.split("\n")
            assert f"| Field: {field}" in first
            if "\n" not in text:
                assert claims.endswith(f"| Written: {_comment(mask_value(text))}")
            field = field.replace("\\u003b", ";")
            assert outcome.endswith(f": Source: {field} | Note: {field}")
        elif last == "locationHint":
            assert new == (mask_value(old) if re.match(r"\w+:/", text) else old)
        elif old != new:
            assert new == mask_value(old) or "note" in at or "source_outcome" in at
            assert "statement" in at or last in VALUE_FIELDS
            assert last not in ("description", "ref")
            free = ("source", "location", "fragment", "general.license", "readme")
            if last in free:
                assert old.startswith("http") and not re.search(r"\s", old)


@pytest.mark.parametrize("text", _CORPUS)
def test_4_a_statement_s_free_text_is_as_stated(text: str) -> None:
    """One that is one URL is a value, whatever its key."""
    graph = _graph(text)
    mask_graph_values(graph)
    assert graph[0]["description"] == graph[1]["name"] == text
    assert graph[2] == _graph(text)[2]
    own = [json.loads(e["statement"]) for e in graph if "statement" in e]
    kept = next(s for s in own if s["schema"].endswith("artifact-metadata/2"))
    one_url = re.fullmatch(r"https?:/\S+", text)
    stated = mask_value(text) if one_url else text
    assert kept["metadata"]["general.license"] == stated
    assert kept["metadata"]["readme"] == [stated]
    fields = next(s for s in own if s["schema"].endswith("fields/2"))
    note = f"Source: {stated} | Outcome: used | Note: {stated}"
    assert fields["source_outcome"] == [note]
    changes = next(s for s in own if s["schema"].endswith("enrichment/1"))["changes"]
    assert changes[0]["after"] == stated and changes[1]["after"][1:] == [1e16, 0.5]
    conflict = next(s for s in own if s["schema"].endswith("conflict/2"))
    assert conflict["candidate"][0]["value"] == stated


def _lines(
    graph: list[dict[str, Any]], caplog: pytest.LogCaptureFixture
) -> list[tuple[str, str]]:
    """The ``(code, message)`` of each line said of *graph*, masked."""
    stated = mask_graph_values(graph)
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        check_graph_credentials(graph, CredentialPolicy(), stated=stated)
    return [(getattr(r, CODE_ATTR, ""), r.getMessage()) for r in caplog.records]


@pytest.mark.parametrize(("text", "masked"), MASKED.values(), ids=MASKED)
def test_5_a_value_is_said_once_and_truly(
    text: str, masked: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Said masked when nothing states it, as written when free text does;
    never both, and the value is in no line."""
    package = {"spdxId": "urn:a", "name": text, "software_homePage": text}
    lines = _lines([dict(package)], caplog)
    assert [code for code, _ in lines] == [_MASKED], lines
    words = {"spdxId": "urn:a", "name": text, "description": f"it is {text} here"}
    lines = _lines([words], caplog)
    codes = [code for code, _ in lines]
    # In free text a value ends at white space, or at a raw delimiter.
    if text == MASKED["over-a-semicolon"][0]:
        assert codes == [_MASKED, _WEAK]
    elif text != MASKED["encoded-deeper-amp"][0]:
        assert codes == [_WEAK], lines
    assert mask_unkept(masked) == masked and all("=S" not in m for _, m in lines)


@pytest.mark.parametrize(
    ("element", "codes"),
    [
        ({"description": "see https://h/x?code=S)."}, [_WEAK]),
        ({"description": "see https://h/x?id=1 and text;code=abc"}, []),
        ({"name": "acme/m?code=S", "description": "of acme/m?code=S."}, [_WEAK]),
        (
            {"name": "acme/m?code=S", "description": "x https://h/y?code=T"},
            [_MASKED, _WEAK],
        ),
        ({"spdxId": "https://f/p?code=S"}, [_WEAK]),
        ({"spdxId": f"https://f/p%3FModel%20Key=S-{_UUID}"}, [_WEAK]),
        ({"spdxId": f"https://f/p%3Fcode=***-{_UUID}#A-1"}, []),
        ({"software_homePage": "https://h/x?code=S&token=T"}, [_WRITTEN]),
        (
            {
                "software_homePage": "https://h/x?code=S&token=T",
                "name": "https://h/x?code=S&token=T",
                "description": "see https://h/x?code=S&token=T now",
            },
            [_WRITTEN],
        ),
        ({"name": "acme?code=S&token=T"}, [_WEAK]),
        ({"type": "software_File", "name": "m?code=S.gguf"}, []),
        ({"statement": '{"schema":"urn:x","u":"https://h/x?code=S"}'}, []),
        (
            {
                "contentType": "application/json",
                "statement": '{"schema":"urn:x", "u": "https://h/x?code=S"}',
            },
            [_WEAK],
        ),
        ({"contentType": "application/json", "statement": "no JSON"}, []),
        ({"contentType": "application/json", "statement": "[1]"}, []),
        (
            {"contentType": "application/json", "statement": "[" * 100_000},
            [],
        ),
    ],
    ids=[
        *("prose", "prose-no-url", "same-text", "two", "given-id", "encoded-id"),
        *("minted-id", "credential", "credential-everywhere", "credential-name"),
        *("file", "no-json-type", "foreign", "no-json", "no-object", "deep"),
    ],
)
def test_5_each_passed_on_text_is_said_once(
    element: dict[str, Any], codes: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    lines = _lines([element], caplog)
    if "urn:x" in str(element) and "contentType" not in element:
        codes = [_WEAK]
    assert [code for code, _ in lines] == codes, lines
    assert all("=S" not in message for _, message in lines)


def test_a_value_with_a_credential_keeps_its_one_fingerprint(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Owner ruling (2026-12-22): stated as the source states it, in every
    place, so the one fingerprint accepts it."""
    url = "https://h/x?token=T&code=S"
    graph: list[dict[str, Any]] = [
        {"spdxId": "urn:a", "software_homePage": url, "name": url}
    ]
    stated = mask_graph_values(graph)
    assert graph[0]["software_homePage"] == graph[0]["name"] == url
    policy = CredentialPolicy(accepted=frozenset([fingerprint(url)]), refuse=True)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        check_graph_credentials(graph, policy, stated=stated)
    assert [getattr(r, CODE_ATTR, "") for r in caplog.records] == [
        "credentials-unsafe/accepted"
    ]


#: The fields that may hold a file's path or a URL.
_PATHS = {"locationHint"}
#: Each string field passed on as stated: free text, a code, a date.
_PASSED_ON = {
    *("ai_domain", "ai_informationAboutApplication"),
    *("ai_informationAboutTraining", "ai_limitation", "ai_modelDataPreprocessing"),
    *("ai_modelExplainability", "ai_standardCompliance", "ai_typeOfModel"),
    *("build_buildId", "build_configSourceEntrypoint", "comment", "contentType"),
    *("context", "dataset_anonymizationMethodUsed"),
    *("dataset_dataCollectionProcess", "dataset_dataPreprocessing"),
    *("dataset_datasetNoise", "dataset_datasetUpdateMechanism"),
    *("dataset_intendedUse", "dataset_knownBias", "description"),
    *("expandedlicensing_additionText", "expandedlicensing_deprecatedVersion"),
    *("expandedlicensing_licenseXml", "expandedlicensing_listVersionAdded"),
    "expandedlicensing_obsoletedBy",
    "expandedlicensing_standardAdditionTemplate",
    "expandedlicensing_standardLicenseHeader",
    *("expandedlicensing_standardLicenseTemplate", "extension_cdxPropName"),
    *("extension_cdxPropValue", "hashValue", "issuingAuthority", "key"),
    *("packageVerificationCodeExcludedFile", "prefix", "security_actionStatement"),
    *("security_impactStatement", "security_statusNotes", "security_vectorString"),
    *("security_vexVersion", "simplelicensing_licenseExpression"),
    *("simplelicensing_licenseListVersion", "simplelicensing_licenseText"),
    *("software_attributionText", "software_copyrightText", "software_sourceInfo"),
    *("specVersion", "standardName", "statement", "summary", "value"),
}


def _string_fields() -> tuple[set[str], set[str]]:
    """The compact names of the string fields and of the ``anyURI`` ones."""
    strings: set[str] = set()
    uris: set[str] = set()
    for cls in vars(spdx_model).values():
        names = vars(cls).get("_OBJ_COMPACT_PROPS") if inspect.isclass(cls) else None
        for compact, held in (names or {}).items():
            kind = held.prop if held.prop is not None else held.reg()
            if isinstance(kind, spdx_model.ListProp):
                kind = kind.prop
            if isinstance(kind, spdx_model.StringProp):
                strings.add(compact)
                if isinstance(kind, spdx_model.AnyURIProp):
                    uris.add(compact)
    return strings, uris


def test_6_each_string_field_is_of_one_kind() -> None:
    strings, uris = _string_fields()
    ids = {key for key, how in URL_FIELDS.items() if how is IDENTIFIER_READING}
    kinds = [ids, set(VALUE_FIELDS), _PATHS]
    assert not any(a & b for i, a in enumerate(kinds) for b in kinds[i + 1 :])
    passed_on = strings - set().union(*kinds)
    assert not passed_on & uris
    assert passed_on == _PASSED_ON


def test_the_exporter_masks_before_a_description_quotes_a_name() -> None:
    exporter = Spdx3JsonExporter()
    info = spdx_model.CreationInfo(
        specVersion="3.0.1",
        createdBy=["urn:agent"],
        created=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    for number in ("1", "2"):
        exporter.add_package(
            spdx_model.software_Package(
                spdxId=f"urn:p{number}", name=f"m{number}?code=S", creationInfo=info
            )
        )
    exporter.object_set.add(
        spdx_model.Relationship(
            spdxId="urn:r",
            from_="urn:p1",
            to=["urn:p2"],
            relationshipType=spdx_model.RelationshipType.contains,
            creationInfo=info,
        )
    )
    text = exporter.to_json(describe_relationship=True)
    assert "=S" not in text and "m1?code=*** contains: m2?code=***" in text
