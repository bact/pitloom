# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``conflict/1`` statements of a dependency's version as written, byte
for byte: the fixture ``dependency-pin-conflict`` (a pin the lock breaks,
two ranges the lock does not meet), at the default provenance settings and
at ``detail = "full"``, ``format = "both"``.

See also: test_dep_version_conflict.py (the records held),
tests/fixtures/projects/README.md (the fixture).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.core.provenance import ProvenanceConfig

pytestmark = pytest.mark.platform  # files

_FIXTURE = (
    Path(__file__).parents[1] / "fixtures" / "projects" / "dependency-pin-conflict"
)
_DECLARED = (
    "Source: pyproject.toml | Kind: manifest | Location: project.dependencies"
    " | Asserter: originator | Basis: declared"
)
_LOCK = "Source: pylock.toml | Kind: lock-file | Asserter: originator | Basis: declared"
_TAIL = (
    '"field":"dependency_version","kind":"conflict",'
    '"schema":"https://bact.github.io/pitloom/provenance/conflict/1"}'
)


def _candidate(source: str, value: str) -> str:
    return f'{{"role":"declared","source":"{source}","value":"{value}"}}'


def _statement(*candidates: str) -> str:
    return '{"candidates":[' + ",".join(candidates) + "]," + _TAIL


_EXPECTED = [
    _statement(_candidate(_DECLARED, "1.15.0"), _candidate(_LOCK, "1.16.0")),
    _statement(
        _candidate(_DECLARED, ">=4"),
        _candidate(_LOCK, "3.6"),
        _candidate(_DECLARED, ">=5"),
    ),
]


@pytest.mark.parametrize(
    "provenance",
    [None, ProvenanceConfig(format="both", detail="full")],
    ids=["default", "full-both"],
)
def test_the_written_statements_byte_for_byte(
    provenance: ProvenanceConfig | None,
) -> None:
    sbom = generate_project_sbom(
        _FIXTURE,
        creation_metadata=CreationMetadata(creation_datetime="2026-01-01T00:00:00Z"),
        offline=True,
        provenance=provenance,
    )
    written = [
        element["statement"]
        for element in json.loads(sbom)["@graph"]
        if "provenance/conflict/1" in element.get("statement", "")
    ]
    assert written == _EXPECTED
