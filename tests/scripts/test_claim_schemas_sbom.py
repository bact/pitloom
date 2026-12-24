# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each provenance statement of an SBOM Pitloom writes for a small
project, offline, meets the generated schema its marker names; and so
does an entry of ``legacy`` as its encoder writes it.

See also: ``tests/scripts/test_claim_schemas_records.py`` (statements
built from synthetic claims, and the faults a schema refuses).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3._provenance_encoders import PitloomV2Encoder
from pitloom.core.provenance import provenance_note
from tests._author_routes import CREATED, isolate
from tests.cli.shared import SAFETENSORS_FIXTURE
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it writes a project and loads a script

_NAMES = (
    cs.FIELDS,
    cs.RUN,
    cs.CONFLICT,
    cs.UNIFICATION,
    cs.ENRICHMENT,
    cs.ARTIFACT_METADATA,
)

_CARD = """\
---
license: mit
base_model: [org/a, org/b]
datasets: [squad, "https://huggingface.co/datasets/org/d"]
---
"""

_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"
description = "A demo"
license = "MIT"

[tool.pitloom.provenance]
detail = "full"
"""


def test_every_statement_of_an_sbom_meets_its_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    isolate(tmp_path, monkeypatch)
    project = tmp_path / "demo"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_text("", encoding="utf-8")
    (project / "pyproject.toml").write_text(_PYPROJECT, encoding="utf-8")
    shutil.copyfile(SAFETENSORS_FIXTURE, project / "demo" / "model.safetensors")
    (project / "demo" / "README.md").write_text(_CARD, encoding="utf-8")
    sbom = json.loads(
        generate_project_sbom(
            project, creation_metadata=CREATED, offline=True, enrich=True
        )
    )
    by_marker = {
        cs.schema(name)["properties"]["schema"]["const"]: name for name in _NAMES
    }
    seen: set[str] = set()
    for element in sbom["@graph"]:
        if element.get("type") != "Annotation":
            continue
        statement = json.loads(element["statement"])
        name = by_marker[statement["schema"]]
        assert cs.meets(name, statement), statement
        seen.add(name)
    assert {cs.FIELDS, cs.RUN, cs.ENRICHMENT} <= seen


def test_a_legacy_entry_holds_its_notes_as_a_list() -> None:
    """Ruling 1A: ``note`` is a list of exact strings, never one string."""
    value = " | ".join(provenance_note(n) for n in ("a |", "b"))
    statement = json.loads(PitloomV2Encoder().encode({"declared_constraint": value}))
    assert statement["legacy"]["declared_constraint"]["note"] == ["a |", "b"]
    assert cs.meets(cs.FIELDS, statement)
    statement["legacy"]["declared_constraint"]["note"] = "a | | b"
    assert not cs.meets(cs.FIELDS, statement)
