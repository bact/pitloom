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

import json
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3.provenance import (
    CONFLICT_SCHEMA_URL,
    ENRICHMENT_SCHEMA_URL,
    EnrichedFieldEntry,
    PitloomV2Encoder,
    build_enrichment_annotation,
    emit_provenance,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter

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
        b"[metadata]\nname = p\nversion = 1.0\n[options]\npython_requires = >=3.10\n"
    )
    (tmp_path / "setup.py").write_bytes(
        b"from setuptools import setup\nsetup(name='p', version='1.0', "
        b"python_requires='>=3.9" + chr(92).encode() + b"ud800')\n"
    )
    graph = json.loads(generate_project_sbom(tmp_path, offline=True))["@graph"]
    (text,) = (
        e["statement"]
        for e in graph
        if e.get("type") == "Annotation" and CONFLICT_SCHEMA_URL in e["statement"]
    )
    return str(text)


def _fields(_: Path) -> str:
    provenance = {"license": "Source: setup.py | Normalized-From: MIT" + _LONE}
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
    changes: list[EnrichedFieldEntry] = [
        {
            "field": "f",
            "before": None,
            "after": "x" + _LONE,
            "role": "inferred",
            "source": "README.md",
        }
    ]
    annotation = build_enrichment_annotation("urn:p", changes, _ci(), "urn:e")
    assert changes[0]["after"] == "x" + _LONE  # the caller's, as it was
    return str(annotation.statement)


@pytest.mark.parametrize(
    ("build", "expected"),
    [
        (
            _conflict,
            '{"candidates":[{"role":"declared","source":"Source: setup.py | '
            'Field: setup(python_requires=...)","value":">=3.9'
            + _SHOWN_JSON
            + '"},{"role":"declared","source":"Source: setup.cfg | Field: '
            'options.python_requires","value":">=3.10"}],'
            '"field":"requires_python","kind":"conflict","schema":"'
            + CONFLICT_SCHEMA_URL
            + '"}',
        ),
        (
            _fields,
            '{"kind":"fields","legacy":{"license":{"normalized-from":"MIT'
            + _SHOWN_JSON
            + '","source":"setup.py"}},"schema":"'
            + PitloomV2Encoder.schema_url
            + '"}',
        ),
        (
            _enrichment,
            '{"changes":[{"after":"x'
            + _SHOWN_JSON
            + '","before":null,"field":"f","role":"inferred",'
            '"source":"README.md"}],"kind":"enrichment","schema":"'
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
