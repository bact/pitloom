# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which strings of copied metadata are values the exporter masks, what it
does with a statement from elsewhere, and that no line shows a value.

See also: tests/export/test_spdx3_credentials_mask.py (the invariants).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import copy
import json
import logging
import re
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

import pitloom
from pitloom.assemble.spdx3._agents import generic_agent
from pitloom.assemble.spdx3._ai_package_comment import writing_tool_line
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo
from pitloom.core.canonical_json import canonical_json, canonical_value
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import (
    check_graph_credentials,
    mask_graph_values,
    mask_object_values,
)
from pitloom.export._spdx3_credentials._check import _raw_written
from pitloom.export._spdx3_credentials._fields import is_value_key
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.logging_config import CODE_ATTR
from tests._linear_time import assert_linear_time
from tests.export.test_spdx3_credentials_mask import _statements

_SOURCES = Path(pitloom.__file__).parent
_BASE = "https://bact.github.io/pitloom/provenance/"
_URL = "https://h.example/x?code=S"
_NAME = "acme/m?Model Key=S"
_PROSE = "Say a; code = x & then b"
_INFO, _WEAK = "credentials-unsafe/masked", "credentials-unsafe"


def _said(
    graph: list[dict[str, Any]], caplog: pytest.LogCaptureFixture
) -> list[tuple[str, str]]:
    stated = mask_graph_values(graph)
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        check_graph_credentials(graph, CredentialPolicy(), stated=stated)
    return [(getattr(r, CODE_ATTR, ""), r.getMessage()) for r in caplog.records]


def _annotation(statement: str) -> dict[str, Any]:
    return {
        "type": "Annotation",
        "spdxId": "urn:n",
        "contentType": "application/json",
        "statement": statement,
    }


def _metadata(metadata: dict[str, Any]) -> str:
    return canonical_json(
        {"schema": _BASE + "artifact-metadata/1", "metadata": metadata}
    )


@pytest.mark.parametrize(
    "key",
    [
        *("general.name", "general.basename", "general.finetune", "general.version"),
        *("general.author", "general.organization", "general.quantized_by"),
        *("general.size_label", "general.license.name", "general.license.link"),
        *("general.base_model.0.name", "general.base_model.0.repo_url", "datasets[1]"),
        *("producer_name", "producer_version", "modelspec.title", "ss_sd_model_name"),
        *("base_model", "license_name", "license_link", "model-index[0].dataset.name"),
        *("software_homePage", "_name_or_path", "Model-ID", "name"),
    ],
)
def test_a_name_a_version_or_a_link_is_a_value(key: str) -> None:
    graph = [_annotation(_metadata({key: _NAME}))]
    assert is_value_key(key)
    mask_graph_values(graph)
    said = json.loads(graph[0]["statement"])["metadata"]
    assert said == {key: "acme/m?Model Key=***"}


@pytest.mark.parametrize(
    "key",
    [
        *("general.description", "general.license", "general.tags", "names", "prompt"),
        *("general.base_model.0.description", "tokenizer.chat_template"),
        *("tokenizer.chat_template.tool_use", "tokenizer.ggml.tokens", "config"),
        *("doc_string", "modelspec.usage_hint", "ss_training_comment", "notes"),
        *("ss_tag_frequency", "widget.text", "extra_gated_prompt", "filename"),
        *("hydra.run.dir", "username", "rename", "0", ""),
    ],
)
def test_any_other_string_is_free_text_unless_it_is_one_url(
    key: str, caplog: pytest.LogCaptureFixture
) -> None:
    texts = [_PROSE, _NAME, f'{{"u": "{_URL}", "lr": 1}}', f"see {_URL} here"]
    for text in texts:
        graph = [_annotation(_metadata({key: text}))]
        assert not is_value_key(key)
        before = graph[0]["statement"]
        codes = [code for code, _ in _said(graph, caplog)]
        assert graph[0]["statement"] == before
        assert codes == ([_WEAK] if "://" in text else [])
    graph = [_annotation(_metadata({key: _URL}))]
    assert [code for code, _ in _said(graph, caplog)] == [_INFO]
    said = json.loads(graph[0]["statement"])["metadata"]
    assert said == {key: "https://h.example/x?code=***"}


@pytest.mark.parametrize(("field", "value"), [("version", True), ("license", False)])
def test_a_schema_key_is_of_the_kind_of_its_field(field: str, value: bool) -> None:
    held = dict.fromkeys(("after", "before", "value", "written"), _NAME)
    held["note"] = f"Value: {_NAME} | {_PROSE} | Written: {_NAME}"
    statements: list[dict[str, Any]] = [
        {"changes": [{"field": field, **held}]},
        {"field": field, "candidates": [held]},
        {"fields": {field: held}},
        {"field": {field: held}},
        {"field": {field: [held]}},
    ]
    for statement in statements:
        graph = [_annotation(canonical_json({"schema": _BASE + "x/1", **statement}))]
        mask_graph_values(graph)
        shown = graph[0]["statement"]
        assert shown.count("Key=***") == (6 if value else 0)
        assert shown.count("Key=S") == (0 if value else 6)
        assert _PROSE in shown
    comment = f"Metadata provenance/1: {field}: Source: a | Value: {_NAME} | {_PROSE}"
    graph = [{"spdxId": "urn:a", "comment": comment.replace(";", "\\u003b")}]
    mask_graph_values(graph)
    assert ("Key=***" in graph[0]["comment"]) is value
    assert "Say a\\u003b code = x & then b" in graph[0]["comment"]


@pytest.mark.parametrize(
    "literal",
    ["12345678901234567890", "NaN", "1.0e5", '1,"n":2', " 1", "1.0", "[" * 3000],
    ids=["integer", "nan", "exponent", "repeated", "space", "float", "deep"],
)
def test_a_statement_not_in_pitloom_s_form_is_passed_on(
    literal: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = f'{{"metadata":{{"general.url":"{_URL}","n":{literal}}},'
    text += f'"schema":"{_BASE}artifact-metadata/1"}}'
    if "[" in literal:
        text = text.replace(literal, literal + "]" * len(literal))
    graph = [_annotation(text)]
    codes = [code for code, _ in _said(graph, caplog)]
    assert graph[0]["statement"] == text
    assert set(codes) == {_WEAK}
    plain = _annotation(text.replace(literal + "]" * len(literal), "1"))
    plain["statement"] = plain["statement"].replace(f'"n":{literal}', '"n":1')
    assert _said([plain], caplog)[0][0] == _INFO  # the form is what differs


@pytest.mark.parametrize("text", ["a = b", "x: y=1 | z: w", "h?id=1&a[0]=%25"])
def test_a_statement_with_nothing_to_mask_is_equal(text: str) -> None:
    """Each statement shape Pitloom writes, a ``field`` that is a map and one
    that is a list too."""
    shapes = _statements(text, "urn:a?b=1")
    written = "\n".join(p.read_text("utf-8") for p in _SOURCES.rglob("*.py"))
    assert set(shapes) == set(re.findall(r'SCHEMA_BASE \+ "([^"]+)"', written))
    shapes["fields/1 of two"] = {"field": {"a:b": {"written": text}, "c": [text]}}
    shapes["other"] = {"field": [text, {"field": None, "note": text}, 1, None]}
    for name, shape in shapes.items():
        statement = canonical_json({"schema": _BASE + name, "kind": "k", **shape})
        graph = [_annotation(statement)]
        mask_graph_values(graph)
        assert graph[0]["statement"] == statement


def test_a_canonical_text_is_read_back() -> None:
    assert canonical_value('{"a":10000000000000000}') == {"a": 1e16}
    for text in ("{", '{"a": 1}', '{"a":1,"a":1}', "NaN"):
        assert canonical_value(text) is None


@pytest.mark.parametrize("quote", ['"', "'", "<", ">", "\\", "`", " "])
def test_a_url_in_a_foreign_text_ends_where_it_is_quoted(
    quote: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = f"x{quote}{_URL}{quote},apikey:hunter2,{quote}https://h.example/y?code=S"
    ((code, line), (other, second)) = _said([_annotation(text)], caplog)
    assert (code, other) == (_WEAK, _WEAK)
    assert "hunter2" not in line and line.startswith("URL=https://h.example/x?code=***")
    assert second.startswith("URL=https://h.example/y?code=***")


def test_a_long_url_in_a_text_is_cut(caplog: pytest.LogCaptureFixture) -> None:
    text = f"https://h.example/{'a' * 5_000}?q={'b' * 5_000}&code=S"
    ((code, line),) = _said([{"spdxId": "urn:a", "description": text}], caplog)
    assert code == _WEAK and len(line) < 1_000
    ((code, line),) = _said([{"spdxId": "urn:a", "name": text}], caplog)
    assert code == _INFO and len(line) < 1_000


@pytest.mark.parametrize(
    "text",
    [
        "acme/m?code=A1&Access Token=SECTOK",
        "acme/m?Api Key=SECTOK&code=A1",
        "https://h/m?code=A1&Access Token=SECTOK",
        "https://h/m?token=T&Access Token=SECTOK",
    ],
)
def test_no_line_shows_a_value_of_either_kind(
    text: str, caplog: pytest.LogCaptureFixture
) -> None:
    """In the value, nor in the id of its element, as a merge gives it."""
    spdx_id = "https://f.example/p?code=A1&Access Token=SECTOK"
    graph = [{"spdxId": spdx_id, "name": text, "software_homePage": text}]
    lines = _said(graph, caplog)
    assert graph[0]["name"] == text and lines
    assert all("SECTOK" not in m and "A1" not in m for _, m in lines)
    assert _INFO not in [code for code, _ in lines]


def test_a_value_masked_beside_one_that_stands_is_said_as_written(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = [{"spdxId": "urn:a", "name": "acme?code=S&session=T"}]
    assert [code for code, _ in _said(graph, caplog)] == [_WEAK]
    assert graph[0]["name"] == "acme?code=***&session=T"


@pytest.mark.parametrize(
    ("element", "codes"),
    [
        ({"spdxId": "https://f.example/p?code=***-1&session=S"}, [_WEAK]),
        ({"spdxId": "https://f.example/p?code=***-1"}, []),
        ({"spdxId": "https://f.example/p?code%3D%2A%2A%2A"}, [_WEAK]),
        ({"software_homePage": "https://h/?%3D_key=***"}, [_INFO]),
        ({"comment": f"Built from {_URL} by hand"}, [_WEAK]),
        ({"name": f"{_URL}&a=1 ", "software_homePage": f"{_URL}&a=1"}, [_INFO]),
        ({"name": "m\\u202e?code=S", "description": "of m\u202e?code=S"}, [_WEAK]),
        (
            {
                "name": "m?code=S",
                "software_packageVersion": "m?code=S&a=1",
                "software_homePage": "m?code=S&c=1",
                "description": "of m?code=S&d=1",
            },
            [_WEAK, _INFO, _INFO],
        ),
    ],
    ids=[
        "minted-beside",
        "minted",
        "encoded-mask",
        "odd-name",
        "comment",
        "padded",
        "escaped",
        "shorter",
    ],
)
def test_what_a_line_says_of_a_value(
    element: dict[str, Any], codes: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    said = _said([{"type": "software_Package", **element}], caplog)
    assert sorted(code for code, _ in said) == sorted(codes)


def test_an_added_dataset_says_its_address_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    stated = {"field": {f"dataset.{_URL}": {"value": _URL}}}
    graph = [_annotation(canonical_json({"schema": _BASE + "x/1", **stated}))]
    lines = _said(graph, caplog)
    assert [code for code, _ in lines] == [_INFO]
    assert "code=S" not in graph[0]["statement"]


@pytest.mark.parametrize("codes", ["ABC", "CBA", "BCA"])
def test_datasets_named_alike_once_masked_are_each_kept(codes: str) -> None:
    """Two or more names that differ in a masked value only share a key:
    a list of their records, one that is a list already joined to it, in
    the order of the card, which tells nothing of the values."""
    urls = [f"https://h.example/d?code={code}" for code in codes]
    records = [
        {"location": f"#/datasets/{at}", "value": url} for at, url in enumerate(urls)
    ]
    entries: list[Any] = [records[0], [records[1], records[1]], records[2]]
    names = [f"dataset.{url}" for url in urls]
    field = {**dict(zip(names, entries, strict=True)), "license": {"value": "mit"}}
    graph = [_annotation(canonical_json({"schema": _BASE + "x/1", "field": field}))]
    mask_graph_values(graph)
    masked = "https://h.example/d?code=***"
    assert json.loads(graph[0]["statement"])["field"] == {
        f"dataset.{masked}": [
            {"location": f"#/datasets/{at}", "value": masked} for at in (0, 1, 1, 2)
        ],
        "license": {"value": "mit"},
    }
    once = copy.deepcopy(graph)
    mask_graph_values(graph)
    assert graph == once


def test_only_a_key_of_the_field_map_names_a_dataset() -> None:
    """Another map's key ``dataset.<URL>`` (a model file's own) stays."""
    data = {"schema": _BASE + "x/1", "metadata": {f"dataset.{_URL}": "text"}}
    graph = [_annotation(canonical_json(data))]
    mask_graph_values(graph)
    assert graph[0]["statement"] == canonical_json(data)


@pytest.mark.parametrize("first", ["", "\f", "\n\x0b  ", "\\u000c", "\\u202e"])
def test_a_licence_s_first_words_are_no_name(first: str) -> None:
    line = "My Custom terms; code = parser, all"
    for kind in ("licenseText", "licenseExpression"):
        for name in (line, line[:25] + "..."):
            shown = ("\\u202e" if "202e" in first else "") + name
            element = {
                "type": "simplelicensing_SimpleLicensingText",
                "name": shown,
                f"simplelicensing_{kind}": f"{first}{line}\nmore",
            }
            mask_graph_values([element])
            assert element["name"] == shown
    other = {"type": "simplelicensing_CustomLicense", "name": _NAME}
    mask_graph_values([other])
    assert other["name"] == "acme/m?Model Key=***"


def test_agents_named_alike_once_masked_are_one() -> None:
    info = spdx3.CreationInfo()
    exporter = Spdx3JsonExporter()
    doc = (info, "d", "427ac392-2e8a-53dd-99f7-c6f3177f6996")
    first, made = generic_agent("A?code=1", doc, exporter)
    second, again = generic_agent("A?code=2", doc, exporter)
    other, _ = generic_agent("B?code=2", doc, exporter)
    assert made is not None and again is None
    assert first == second != other


def test_a_writing_tool_and_its_version_are_masked_each() -> None:
    info = AiModelFormatInfo(
        model_format=AiModelFormat.ONNX,
        writing_tool="pt?code=S 2",
        writing_tool_version="2?code=S",
    )
    assert writing_tool_line(info) == "Model file written by: pt?code=*** 2?code=***"


def test_a_list_and_a_string_of_an_element_are_masked_in_memory() -> None:
    package = spdx3.software_Package(name=_NAME)
    package.software_attributionText = [_URL]
    reference = spdx3.ExternalRef(locator=[_URL, "x"])
    package.externalRef = [reference]
    objects = spdx3.SHACLObjectSet()
    objects.add(package)
    mask_object_values(objects)
    assert package.name == "acme/m?Model Key=***"
    assert list(package.software_attributionText) == [_URL]
    assert list(reference.locator) == ["https://h.example/x?code=***", "x"]


def test_each_object_is_masked_in_the_fields_of_its_class() -> None:
    """Two of a class, with one of another between them."""
    objects = spdx3.SHACLObjectSet()
    made: list[spdx3.Element] = [
        spdx3.software_Package(software_homePage=_URL),
        spdx3.SpdxDocument(name=_URL),
        spdx3.software_Package(software_homePage=_URL),
    ]
    for number, element in enumerate(made):
        element.spdxId = f"https://x/{number}"
        objects.add(element)
    mask_object_values(objects)
    texts = [str(getattr(e, "software_homePage", None) or e.name) for e in made]
    assert len(set(texts)) == 1
    assert "***" in texts[0]


@pytest.mark.platform
@pytest.mark.parametrize("head", ["", "x" * 40], ids=["short", "long"])
def test_the_search_for_a_value_that_stands_is_linear(head: str) -> None:
    """As many values as strings, each stated masked and one of two raw."""

    def run(text: str) -> object:
        count = len(text) // 100
        urls = [
            f"https://h.example/{head}{i}?code=***&id={i % 7}" for i in range(count)
        ]
        prose = [f"see {u.replace('***', 'S')} now" for u in urls[::2]]
        graph = [{"spdxId": "urn:a", "description": " ".join(prose), "summary": urls}]
        found = _raw_written(graph, urls)
        assert found == set(urls[::2])
        return found

    assert_linear_time(run, lambda n: "x" * n, 40_000)
