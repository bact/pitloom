# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A lone surrogate in a value a provenance statement records (a conflict
record, a ``fields`` statement, an enrichment statement) is written as
text, never a crash of the RFC 8785 writer, and the caller's value is left
as it was.

See also: test_conflict_display_escape.py (the display escape of a conflict
record), test_lone_surrogates.py (the escape itself).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3._provenance_encoders import display_statement
from pitloom.assemble.spdx3.provenance import (
    ENRICHMENT_SCHEMA_URL,
    PitloomEncoder,
    build_enrichment_annotation,
    emit_provenance,
)
from pitloom.core import claim as cm
from pitloom.core.claim import CONFLICT_SCHEMA
from pitloom.core.claim_entry import claims_entry
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._claim_entries import file_entry
from tests._enrichment import card_field

pytestmark = pytest.mark.platform

#: A lone surrogate, as ``json.loads`` gives one for its escape.
_LONE = chr(0xD800)
#: The same written as text, as a statement's JSON text spells it.
_SHOWN_JSON = chr(92) * 2 + "ud800"


def _ci() -> spdx3.CreationInfo:
    return spdx3.CreationInfo(
        specVersion="3.0.1",
        created=datetime(2026, 1, 1, tzinfo=timezone.utc),
        createdBy=["https://spdx.org/spdxdocs/d#A"],
    )


def _conflict(tmp_path: Path) -> str:
    """Through a project build: ``setup.py`` and ``setup.cfg`` disagree."""
    (tmp_path / "setup.cfg").write_bytes(
        b"[metadata]\nname = p\nversion = 1.0\ndescription = Internal\n"
    )
    (tmp_path / "setup.py").write_bytes(
        b"from setuptools import setup\nsetup(name='p', version='1.0', "
        b"description='Custom" + chr(92).encode() + b"ud800')\n"
    )
    graph = json.loads(generate_project_sbom(tmp_path, offline=True))["@graph"]
    (text,) = (
        e["statement"]
        for e in graph
        if e.get("type") == "Annotation" and CONFLICT_SCHEMA in e["statement"]
    )
    return str(text)


def _fields(_: Path) -> str:
    provenance: dict[str, str] = {
        "license": cm.ClaimText(file_entry("LICENSE") + " | Note: MIT" + _LONE)
    }
    package = spdx3.software_Package(spdxId="urn:p", name="p", creationInfo=_ci())
    annotation = emit_provenance(
        package,
        provenance,
        _ci(),
        "d",
        "00000000-0000-0000-0000-000000000000",
        Spdx3JsonExporter(),
    )
    assert annotation is not None
    assert provenance["license"].endswith(_LONE)  # the caller's, as it was
    return str(annotation.statement)


def _enrichment(_: Path) -> str:
    claim = card_field("f", "x" + _LONE).claim
    added = {"f": claims_entry(claim)}
    annotation = build_enrichment_annotation("urn:p", added, _ci(), "urn:e")
    assert claim.value == "x" + _LONE  # the caller's, as it was
    return str(annotation.statement)


@pytest.mark.parametrize(
    ("build", "expected"),
    [
        (
            _conflict,
            '{"candidate":[{"asserter":"originator","basis":"declared",'
            '"kind":"manifest","location":"description","method":"parsed",'
            '"rule":"source-order","slot":"description",'
            '"source":"setup.py","status":"selected",'
            '"technique":"call-keyword","value":"Custom'
            + _SHOWN_JSON
            + '"},{"asserter":"originator","basis":"declared",'
            '"kind":"manifest","location":"metadata.description",'
            '"source":"setup.cfg","status":"passed-over","value":"Internal"}],'
            '"field":"description","kind":"conflict",'
            '"rule":{"description":"source-order"},"schema":"' + CONFLICT_SCHEMA + '"}',
        ),
        (
            _fields,
            '{"field":{"license":{"asserter":"originator","basis":"declared",'
            '"kind":"package-file","note":"MIT'
            + _SHOWN_JSON
            + '","source":"LICENSE"}},"kind":"fields","schema":"'
            + PitloomEncoder.schema_url
            + '"}',
        ),
        (
            _enrichment,
            '{"field":{"f":{"asserter":"originator","basis":"declared",'
            '"kind":"card","location":"#/x","source":"README.md","value":"x'
            + _SHOWN_JSON
            + '"}},"kind":"enrichment","schema":"'
            + ENRICHMENT_SCHEMA_URL
            + '"}',
        ),
    ],
    ids=["conflict", "fields", "enrichment"],
)
def test_a_lone_surrogate_is_written_as_text(
    build: Callable[[Path], str], expected: str, tmp_path: Path
) -> None:
    assert build(tmp_path) == expected


@pytest.mark.parametrize(
    ("statement", "shown"),
    [
        ({"a": {"k": [_LONE]}}, '{"a":{"k":["' + _SHOWN_JSON + '"]}}'),
        ({"a": {_LONE: 1}}, '{"a":{"' + _SHOWN_JSON + '":1}}'),
        ({"a": {"k": ["b"]}}, '{"a":{"k":["b"]}}'),
    ],
    ids=["value", "key", "none"],
)
def test_a_statement_is_shown_and_left_as_it_was(
    statement: dict[str, object], shown: str
) -> None:
    before = copy.deepcopy(statement)
    assert display_statement(statement) == (shown, False)
    assert statement == before
