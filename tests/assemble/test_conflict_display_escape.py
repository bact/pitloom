# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A conflict record (``conflict/1``, or a project field's ``conflict/2``)
is display-escaped as a ``fields`` or enrichment statement is: on every route
that builds one, noted where the route has a collector, once only, and
through a fragment merge as its sibling statements are.

See also: test_annotation_provenance_annotations.py (the record's shape),
test_fragments_display_text.py (a fragment's display text).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from contextlib import AbstractContextManager, nullcontext
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3.deps_license import build_license_elements
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.assemble.spdx3.provenance import (
    CONFLICT_SCHEMA_URL,
    PitloomV2Encoder,
    build_conflict_annotation,
    build_enrichment_annotation,
)
from pitloom.core.claim import CONFLICT_SCHEMA
from pitloom.core.config import FragmentConfig
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ConflictCandidate
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license_text_match import LicenseTextReading
from tests._enrichment import card_field
from tests._license_graph import fragment_graph, write_fragment

pytestmark = pytest.mark.platform

#: U+202E, U+200B, a byte order mark and BEL, as read from a source.
_HOSTILE = "\u202e\u200b\ufeff\x07"
#: The same, display-escaped: the six characters of each escape.
_SHOWN = "\\u202e\\u200b\\ufeff\\u0007"
#: The same once more, as the JSON text of a statement spells it.
_SHOWN_JSON = "\\\\u202e\\\\u200b\\\\ufeff\\\\u0007"
_SUBJECT = "https://spdx.org/spdxdocs/d#P"
_FRAG = "https://spdx.org/spdxdocs/frag"


def _ci() -> spdx3.CreationInfo:
    return spdx3.CreationInfo(
        _id="_:ci",
        specVersion="3.0.1",
        created=datetime(2026, 1, 1, tzinfo=timezone.utc),
        createdBy=["https://spdx.org/spdxdocs/d#A"],
    )


def _candidates(value: str) -> list[ConflictCandidate]:
    return [
        {"value": value, "role": "declared", "source": "Source: setup.py"},
        {"value": "Apache-2.0", "role": "declared", "source": "Source: setup.cfg"},
    ]


def _conflict(value: str) -> str:
    annotation = build_conflict_annotation(
        _SUBJECT, "license", _candidates(value), _ci(), f"{_SUBJECT}-c"
    )
    return str(annotation.statement)


def test_a_conflict_value_is_escaped_as_in_an_enrichment_or_fields_statement() -> None:
    value = "MIT" + _HOSTILE
    conflict = _conflict(value)
    enrichment = build_enrichment_annotation(
        _SUBJECT,
        {"license": claims_entry(card_field("license", value).claim)},
        _ci(),
        f"{_SUBJECT}-e",
    ).statement
    fields = PitloomV2Encoder().encode(
        {"license": f"Source: setup.py | Normalized-From: {value}"}
    )
    shown = "MIT" + _SHOWN
    assert json.loads(conflict)["candidates"][0]["value"] == shown
    assert json.loads(str(enrichment))["field"]["license"]["value"] == shown
    assert json.loads(fields)["legacy"]["license"]["normalized-from"] == shown
    assert f'"value":"MIT{_SHOWN_JSON}"' in conflict
    assert not any(char in conflict for char in _HOSTILE)


def _setuptools(root: Path) -> AbstractContextManager[Any]:
    """``setup.py`` and ``setup.cfg`` stating different licences,
    ``setup.py``'s with the controls (the document's field conflicts)."""
    (root / "setup.cfg").write_bytes(
        b"[metadata]\nname = p\nversion = 1.0\nlicense = MIT\n"
    )
    (root / "setup.py").write_bytes(
        b"from setuptools import setup\nsetup(name='p', version='1.0', "
        b"license='Custom\\u202e\\u200b\\ufeff\\x07 terms')\n"
    )
    return nullcontext()


def _licence(root: Path) -> AbstractContextManager[Any]:
    """A licence text with the controls declared, another licence detected
    (the main package's licence conflict, each candidate with a ``ref``)."""
    (root / "pyproject.toml").write_bytes(
        b'[project]\nname = "p"\nversion = "1"\n'
        b'license = {text = "Custom\\u202e\\u200b\\ufeff\\u0007 terms"}\n'
    )
    (root / "LICENSE").write_bytes(b"Apache License\nVersion 2.0\n")
    return patch(
        "pitloom.extract._license.read_license_text",
        autospec=True,
        return_value=LicenseTextReading("Apache-2.0"),
    )


def _dependency(root: Path) -> AbstractContextManager[Any]:
    """An arbitrary-equality pin (``===``, any text) with the controls
    against the version a ``pylock.toml`` resolves."""
    (root / "pyproject.toml").write_bytes(
        b'[project]\nname = "p"\nversion = "1"\n'
        b'dependencies = ["requests===1.2.3\\u202e\\u200b\\ufeff\\u0007"]\n'
    )
    (root / "pylock.toml").write_bytes(
        b'lock-version = "1.0"\ncreated-by = "x"\n'
        b'[[packages]]\nname = "requests"\nversion = "1.2.4"\n'
    )
    return nullcontext()


@pytest.mark.parametrize(
    ("project", "field", "shown"),
    [
        (_setuptools, "license", "Custom" + _SHOWN + " terms"),
        (_licence, "license", "Custom" + _SHOWN + " terms"),
        (_dependency, "dependency_version", "1.2.3" + _SHOWN),
    ],
    ids=["field-conflicts", "licence", "dependency-version"],
)
def test_each_route_writes_its_conflict_record_escaped(
    project: Any, field: str, shown: str, tmp_path: Path
) -> None:
    with project(tmp_path):
        sbom = generate_project_sbom(tmp_path, offline=True, use_lockfile=True)
    graph = json.loads(sbom)["@graph"]
    (text,) = (
        e["statement"]
        for e in graph
        if e.get("type") == "Annotation" and '"kind":"conflict"' in e["statement"]
    )
    record = json.loads(text)
    assert record["field"] == field
    typed = project is _setuptools
    assert record["schema"] == (CONFLICT_SCHEMA if typed else CONFLICT_SCHEMA_URL)
    candidates = record["candidate" if typed else "candidates"]
    assert shown in [c["value"] for c in candidates]
    assert not any(char in text for char in _HOSTILE)
    # The ids it names are byte-exact: each names an element of the graph.
    ids = {e.get("spdxId") for e in graph}
    assert {c["ref"] for c in candidates if "ref" in c} <= ids


def test_a_dependency_pin_from_a_file_is_escaped_in_the_record(
    tmp_path: Path,
) -> None:
    _dependency(tmp_path)
    sbom = generate_project_sbom(tmp_path, offline=True, use_lockfile=True)
    (text,) = (
        e["statement"]
        for e in json.loads(sbom)["@graph"]
        if e.get("type") == "Annotation" and CONFLICT_SCHEMA_URL in e["statement"]
    )
    assert text == (
        '{"candidates":[{"role":"declared","source":"Source: pyproject.toml'
        " | Kind: manifest | Location: project.dependencies | Asserter:"
        ' originator | Basis: declared","value":"1.2.3'
        + _SHOWN_JSON
        + '"},{"role":"declared","source":"Source: pylock.toml | Kind:'
        " lock-file | Asserter: originator | Basis: declared"
        '","value":"1.2.4"}],"field":"dependency_version",'
        '"kind":"conflict","schema":"' + CONFLICT_SCHEMA_URL + '"}'
    )


@pytest.mark.parametrize(
    ("license_id", "noted"),
    [("Custom" + _HOSTILE + " terms", True), ("MIT", False)],
    ids=["escaped", "benign"],
)
def test_a_licence_conflict_is_noted_in_the_collector_given(
    license_id: str, noted: bool
) -> None:
    escapes = StatementEscapes()
    build_license_elements(
        license_id,
        _SUBJECT,
        "Source: pyproject.toml | Field: project.license",
        _ci(),
        "d",
        "00000000-0000-0000-0000-000000000000",
        Spdx3JsonExporter(),
        concluded_license_id="Apache-2.0",
        concluded_license_provenance="Source: LICENSE",
        escapes=escapes,
    )
    assert ((_SUBJECT, "statement") in escapes.noted) is noted


def test_an_escaped_value_is_not_escaped_again() -> None:
    once = _conflict("MIT" + _HOSTILE)
    escapes = StatementEscapes()
    shown = json.loads(once)["candidates"][0]["value"]
    again = build_conflict_annotation(
        _SUBJECT, "license", _candidates(shown), _ci(), f"{_SUBJECT}-c", escapes=escapes
    ).statement
    assert json.loads(once)["candidates"][0]["value"] == "MIT" + _SHOWN
    assert again == once
    assert not escapes.noted


def _merged(tmp_path: Path, statements: list[str]) -> list[str]:
    """Each of *statements*, an Annotation of a fragment, as the merge of
    that fragment writes it."""
    elements: list[dict[str, Any]] = [
        {"type": "software_Package", "spdxId": f"{_FRAG}#P", "name": "p"}
    ]
    elements += [
        {
            "type": "Annotation",
            "spdxId": f"{_FRAG}#N{n}",
            "annotationType": "other",
            "contentType": "application/json",
            "subject": f"{_FRAG}#P",
            "statement": statement,
        }
        for n, statement in enumerate(statements)
    ]
    write_fragment(tmp_path / "f.spdx3.json", fragment_graph(elements, _FRAG))
    exporter = Spdx3JsonExporter()
    exporter.add_document(
        spdx3.SpdxDocument(spdxId="https://spdx.org/spdxdocs/m", creationInfo=_ci())
    )
    merge_fragments(tmp_path, [FragmentConfig(path="f.spdx3.json")], exporter)
    graph = json.loads(exporter.to_json())["@graph"]
    by_id = {e["spdxId"]: e for e in graph if e.get("type") == "Annotation"}
    return [by_id[f"{_FRAG}#N{n}"]["statement"] for n in range(len(statements))]


def test_a_fragment_conflict_record_passes_a_merge_as_a_fields_statement(
    tmp_path: Path,
) -> None:
    value = "MIT" + _HOSTILE
    raw_conflict = json.dumps(
        {
            "candidates": [{"role": "declared", "source": "x", "value": value}],
            "field": "license",
            "kind": "conflict",
            "schema": CONFLICT_SCHEMA_URL,
        }
    )
    raw_fields = json.dumps(
        {
            "kind": "fields",
            "legacy": {"license": {"source": "x", "normalized-from": value}},
            "schema": PitloomV2Encoder.schema_url,
        }
    )
    built = _conflict(value)
    conflict, fields, rebuilt = _merged(tmp_path, [raw_conflict, raw_fields, built])
    # Treated as its sibling is, whatever the merge does to either.
    assert (conflict == raw_conflict) is (fields == raw_fields)
    # What a build wrote is merged again as it is: no second escape.
    assert rebuilt == built
