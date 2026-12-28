# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.export._spdx3_credentials` on the JSON
statements Pitloom writes (artifact metadata, conflicts, enrichments,
unifications, field provenance): every string in one is read as a whole
value, wherever it is nested, an earlier release's statement too; a
statement of another schema is not. Also
the ``identifier`` of every ``externalIdentifierType``.

See also: tests/export/test_spdx3_credentials.py (every other field read)
and tests/export/test_spdx3_credentials_comment.py (the provenance comment).
"""

from __future__ import annotations

import json
import logging
import struct
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3 import provenance as assemble_provenance
from pitloom.assemble.spdx3._provenance_encoders import PitloomV2Encoder
from pitloom.assemble.spdx3.provenance import ARTIFACT_METADATA_SCHEMA_URL
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import CONFLICT_SCHEMA, SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import (
    PITLOOM_SCHEMA_PREFIX,
    GraphFinding,
    check_graph_credentials,
    find_graph_credentials,
    mask_graph_values,
)
from pitloom.logging_config import _WARNED_ONCE
from pitloom.messages import code_of

_SECRET = "S3CRET"
_URL = f"https://u:{_SECRET}@h.example/x"
_A = assemble_provenance
_SCHEMAS = {
    "artifact-metadata": ARTIFACT_METADATA_SCHEMA_URL,
    "conflict": _A.CONFLICT_SCHEMA_URL,
    "enrichment": _A.ENRICHMENT_SCHEMA_URL,
    "unification": _A.UNIFICATION_SCHEMA_URL,
    "fields": PitloomV2Encoder.schema_url,
}


def _one(graph: list[dict[str, Any]]) -> GraphFinding:
    """The one finding of *graph*."""
    found = find_graph_credentials(graph)
    assert len(found) == 1, found
    return found[0]


def _element(statement: dict[str, Any]) -> dict[str, Any]:
    return {
        "spdxId": "urn:a",
        "type": "Annotation",
        "contentType": "application/json",
        "statement": json.dumps(statement),
    }


def test_every_schema_pitloom_writes_is_under_the_prefix_read() -> None:
    """A drift guard: a statement schema outside the prefix is never read."""
    assert all(url.startswith(PITLOOM_SCHEMA_PREFIX) for url in _SCHEMAS.values())


#: Each statement kind and leaf shape: the statement, the pointer refused.
_STATEMENTS: dict[str, tuple[dict[str, Any], str]] = {
    "artifact-metadata-scalar": (
        {"schema": _SCHEMAS["artifact-metadata"], "metadata": {"source_url": _URL}},
        "/statement/metadata/source_url",
    ),
    "artifact-metadata-list": (
        {"schema": _SCHEMAS["artifact-metadata"], "metadata": {"urls": ["a", _URL]}},
        "/statement/metadata/urls/1",
    ),
    "artifact-metadata-nested": (
        {
            "schema": _SCHEMAS["artifact-metadata"],
            "metadata": {"a/b~c": [{"deep": {"url": _URL}}]},
        },
        "/statement/metadata/a~1b~0c/0/deep/url",
    ),
    "conflict-candidate": (
        {
            "schema": _SCHEMAS["conflict"],
            "field": "homepage",
            "candidates": [
                {"source": "pyproject.toml", "value": "https://h.example/"},
                {"source": "PKG-INFO", "value": _URL},
            ],
        },
        "/statement/candidates/1/value",
    ),
    "conflict-record-candidate": (
        {
            "schema": CONFLICT_SCHEMA,
            "field": "project_url.Homepage",
            "candidate": [
                {"source": "setup.py", "status": "selected", "value": "x"},
                {"source": "setup.cfg", "status": "passed-over", "value": _URL},
            ],
        },
        "/statement/candidate/1/value",
    ),
    "enrichment-value": (
        {
            "schema": _SCHEMAS["enrichment"],
            "field": {"base_model": [{"value": "x"}, {"value": _URL}]},
        },
        "/statement/field/base_model/1/value",
    ),
    "unification-fragment": (
        {"schema": _SCHEMAS["unification"], "fragment": [_URL]},
        "/statement/fragment/0",
    ),
    "fields-value-segment": (
        {"schema": _SCHEMAS["fields"], "fields": {"f": {"value": _URL}}},
        "/statement/fields/f/value",
    ),
}


@pytest.mark.parametrize("name", sorted(_STATEMENTS))
def test_each_string_of_a_pitloom_statement_is_refused_with_its_place(
    name: str, caplog: pytest.LogCaptureFixture
) -> None:
    statement, pointer = _STATEMENTS[name]
    found = _one([_element(statement)])
    assert (found.element, found.pointer, found.value) == ("urn:a", pointer, _URL)
    with caplog.at_level(logging.ERROR), pytest.raises(ValueError) as caught:
        check_graph_credentials([_element(statement)], CredentialPolicy(refuse=True))
    assert code_of(caught.value) == "credentials-unsafe/refused"
    assert _SECRET not in caplog.text


@pytest.mark.parametrize(
    "statement",
    [
        {"schema": _SCHEMAS["artifact-metadata"], "metadata": {"d": f"See {_URL}"}},
        {"schema": _SCHEMAS["enrichment"], "field": {"description": f"See {_URL}"}},
        {"schema": CONFLICT_SCHEMA, "field": "summary", "summary": f"See {_URL}"},
        {"schema": _SCHEMAS["fields"], "field": {"license": {"value": f"See {_URL}"}}},
    ],
    ids=["metadata", "enrichment", "conflict", "claim"],
)
def test_copied_prose_is_never_read(statement: dict[str, Any]) -> None:
    assert not find_graph_credentials([_element(statement)])
    fields = {"schema": _SCHEMAS["fields"], "field": {"name": f"See {_URL}"}}
    assert find_graph_credentials([_element(fields)])


@pytest.mark.parametrize(
    "statement",
    [
        {"schema": _SCHEMAS["artifact-metadata"], "metadata": {_URL: "key only"}},
        {"schema": "https://example.com/other/1", "metadata": {"u": _URL}},
        {"schema": f"x{PITLOOM_SCHEMA_PREFIX}", "metadata": {"u": _URL}},
        {"schema": 1, "metadata": {"u": _URL}},
        {"metadata": {"u": _URL}},
        {"schema": "https://pitloom.dev.example/x/1", "metadata": {"u": _URL}},
    ],
    ids=[
        "key",
        "other-schema",
        "prefix-mid",
        "schema-not-text",
        "none",
        "look-alike-host",
    ],
)
def test_a_key_or_a_statement_of_another_schema_is_read(
    statement: dict[str, Any],
) -> None:
    """Of another schema, as text: at the statement, the URL alone shown."""
    found = _one([_element(statement)])
    assert found.pointer.startswith("/statement")
    assert found.shown == _URL.replace(f"u:{_SECRET}", "***:***")


#: The base of the markers of Pitloom 0.25.2 and earlier.
_OLD_BASE = "https://pitloom.dev/provenance/"


def _old(statement: dict[str, Any]) -> dict[str, Any]:
    """*statement* under the marker an earlier release wrote."""
    kind = statement["schema"].removeprefix(SCHEMA_BASE)
    return {**statement, "schema": _OLD_BASE + kind}


@pytest.mark.parametrize("name", sorted(_STATEMENTS))
def test_a_statement_with_an_earlier_releases_marker_is_checked(
    name: str, caplog: pytest.LogCaptureFixture
) -> None:
    statement, pointer = _STATEMENTS[name]
    element = _element(_old(statement))
    written = element["statement"]
    assert _OLD_BASE in written and _SECRET in written
    found = _one([element])
    assert (found.pointer, found.value) == (pointer, _URL)
    with caplog.at_level(logging.ERROR), pytest.raises(ValueError):
        check_graph_credentials([element], CredentialPolicy(refuse=True))
    assert element["statement"] == written
    assert _SECRET not in caplog.text


@pytest.mark.parametrize("base", [SCHEMA_BASE, _OLD_BASE], ids=["new", "old"])
def test_joined_notes_are_read_apart_under_either_marker(base: str) -> None:
    note = f"see docs | {_URL}"
    statement = {"schema": base + "fields/1", "fields": {"f": {"note": note}}}
    assert _one([_element(statement)]).value == _URL


@pytest.mark.parametrize(
    "url",
    [
        "https://h.example/x?code=***",
        "https://***:***@h.example/x",
        "https://h.example/x",
        "Uses a token and a password.",
    ],
    ids=["masked-code", "masked-userinfo", "plain", "prose"],
)
def test_an_earlier_statement_is_told_of_as_todays_is(
    url: str, caplog: pytest.LogCaptureFixture
) -> None:
    """A value already masked, or none, draws the same lines under either
    marker."""
    statement = {
        "schema": ARTIFACT_METADATA_SCHEMA_URL,
        "metadata": {"source_url": url},
    }
    said = []
    for one in (statement, _old(statement)):
        caplog.clear()
        element = _element(one)
        written = element["statement"]
        with caplog.at_level(logging.DEBUG):
            check_graph_credentials([element], CredentialPolicy())
        assert element["statement"] == written
        said.append([(r.levelno, r.getMessage()) for r in caplog.records])
        _WARNED_ONCE.clear()
    assert said[0] == said[1]


@pytest.mark.parametrize("refuse", [False, True], ids=["warn", "refuse"])
@pytest.mark.parametrize(
    "value",
    [f"org/m?code={_SECRET}", f"org/m?model_key={_SECRET}"],
    ids=["code", "model-key"],
)
def test_an_earlier_statements_value_with_no_url_is_warned_as_written(
    value: str, refuse: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """A weak value, so warned of in the ``refuse`` mode too, never refused."""
    statement = _old(
        {
            "schema": ARTIFACT_METADATA_SCHEMA_URL,
            "metadata": {"general.name": value},
        }
    )
    element = _element(statement)
    element["statement"] = canonical_json(statement)
    written = element["statement"]
    stated = mask_graph_values([element])
    with caplog.at_level(logging.DEBUG):
        check_graph_credentials(
            [element], CredentialPolicy(refuse=refuse), stated=stated
        )
    assert element["statement"] == written and _SECRET in written
    assert [(r.levelno, getattr(r, "pitloom_code", None)) for r in caplog.records] == [
        (logging.WARNING, "credentials-unsafe")
    ]
    assert "states it as written" in caplog.text
    assert _SECRET not in caplog.text


def test_masking_leaves_an_earlier_statement_as_written() -> None:
    url = f"https://h.example/x?code={_SECRET}"
    statement = {
        "schema": ARTIFACT_METADATA_SCHEMA_URL,
        "metadata": {"source_url": url},
    }
    new, old = _element(statement), _element(_old(statement))
    for element, one in ((new, statement), (old, _old(statement))):
        element["statement"] = canonical_json(one)
    written = old["statement"]
    stated = mask_graph_values([new, old])
    assert _SECRET not in new["statement"]  # today's is masked
    assert old["statement"] == written
    assert url in stated.as_written


def test_a_json_text_statement_that_is_not_an_object_is_read_as_text() -> None:
    element = _element({})
    element["statement"] = json.dumps([_URL])
    assert _one([element]).pointer == "/statement"


#: A realistic value of each ``externalIdentifierType`` but ``urlScheme``.
_IDENTIFIERS = [
    ("cpe22", "cpe:/a:apache:http_server:2.4.1"),
    ("cpe23", "cpe:2.3:a:mail\\@x:prod:1.0:*:*:*:*:*:*:*"),
    ("email", "Alice Smith <alice@example.com>"),
    ("email", "git@github.com"),
    ("gitoid", "gitoid:blob:sha1:261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64"),
    ("other", "10.57967/hf/1234"),
    ("other", "https://doi.org/10.1/x"),
    ("packageUrl", "pkg:pypi/foo@1.0"),
    ("securityOther", "GHSA-xxxx-yyyy-zzzz"),
    ("swhid", "swh:1:cnt:94a9ed024d3859793618152ea559a168bbcbb5e2;origin=x"),
    ("swid", "swid:2df9de35-0aff-4a86-ace6-f7dddd1ade4c"),
]


@pytest.mark.parametrize(("kind", "value"), _IDENTIFIERS, ids=lambda x: x[:12])
def test_an_identifier_of_any_type_with_no_credential_has_no_finding(
    kind: str, value: str
) -> None:
    """Every ``identifier`` is read (a model's DOI is ``other``): no
    realistic identifier of any type is a finding."""
    element = {
        "spdxId": "urn:a",
        "externalIdentifier": [{"externalIdentifierType": kind, "identifier": value}],
    }
    assert not find_graph_credentials([element])


def _safetensors(path: Path, metadata: dict[str, str]) -> Path:
    header = json.dumps(
        {
            "__metadata__": metadata,
            "w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]},
        }
    ).encode()
    path.write_bytes(struct.pack("<Q", len(header)) + header + b"\0\0\0\0")
    return path


@pytest.mark.platform
def test_a_model_metadata_url_is_refused_end_to_end(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A model's metadata is copied into its artifact-metadata statement:
    a credential there refuses the SBOM, a prose one does not."""
    model = _safetensors(
        tmp_path / "m.safetensors",
        {"source_url": _URL, "description": f"Trained on {_URL} data"},
    )
    out = tmp_path / "o.json"
    with caplog.at_level(logging.ERROR), pytest.raises(ValueError) as caught:
        generate_model_sbom(
            model, output_path=out, credentials=CredentialPolicy(refuse=True)
        )
    assert code_of(caught.value) == "credentials-unsafe/refused"
    assert not out.exists() and _SECRET not in caplog.text
    assert caplog.text.count("holds a credential") == 1
    assert "/statement/metadata/source_url" in caplog.text


@pytest.mark.parametrize(
    ("field", "value", "found"),
    [
        ("license", f"MIT OR {_URL}", True),
        ("license", f"LicenseRef-{_URL}", True),
        ("license", f"See {_URL}", False),
        ("license", f"MIT ORE {_URL}", False),
        ("description", f"MIT OR {_URL}", False),
    ],
)
def test_a_licence_expression_is_read_by_its_words(
    field: str, value: str, found: bool
) -> None:
    """In its claim and in the comment that states the claim."""
    claim = {"schema": _SCHEMAS["fields"], "field": {field: {"value": value}}}
    assert bool(find_graph_credentials([_element(claim)])) is found
    comment = f"Metadata provenance/2: {field}: Source: a | Value: {value}"
    assert bool(find_graph_credentials([{"comment": comment}])) is found
