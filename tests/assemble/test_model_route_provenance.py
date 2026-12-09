# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One model, found in the project directory and found inside the wheel
built from it, on the routes ``embed-wheel --project-dir``
(``embed_wheel_sbom(project_dir=...)``) and ``wheel --embed``
(``generate_wheel_sbom()``): the same ``ai_AIPackage``, but for the source
its provenance names.

The wheel route names the model by its path inside the wheel, with the
wheel as ``Container``; the project route by its file name, with no
``Container``. Every other part of each entry is equal.

See also: ``scripts/manual_cli_checks/_model_routes.py`` (check 3, the same
comparison on wheels built by Hatchling through the CLI),
tests/extract/scanner/test_scanner_source_name.py (the naming itself).
"""

from __future__ import annotations

import dataclasses
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_wheel_sbom
from pitloom.assemble.spdx3._provenance_comment import read_provenance_comment_line
from pitloom.core.claim import Claim, ParsedClaim
from pitloom.core.creation import CreationMetadata
from pitloom.embed import ConfigOverrides, embed_wheel_sbom
from tests._wheel_models import safetensors_bytes, write_model_wheel

pytestmark = pytest.mark.platform

_MODEL = "tiny.safetensors"
_MEMBER = f"demo/{_MODEL}"
_CREATION = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
_PYPROJECT = (
    '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
    '\n[project]\nname = "demo"\nversion = "0.1"\n'
    '\n[tool.hatch.build.targets.wheel]\npackages = ["demo"]\n'
)


def _members() -> dict[str, bytes]:
    return {"demo/__init__.py": b"x = 1\n", _MEMBER: safetensors_bytes()}


def _project(root: Path) -> Path:
    for name, data in _members().items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(data)
    (root / "pyproject.toml").write_bytes(_PYPROJECT.encode())
    return root


def _model(sbom: str) -> dict[str, Any]:
    """The one ``ai_AIPackage`` of *sbom*, ``spdxId`` dropped."""
    (found,) = [e for e in json.loads(sbom)["@graph"] if e["type"] == "ai_AIPackage"]
    return {k: v for k, v in found.items() if k != "spdxId"}


def _split(model: dict[str, Any]) -> tuple[dict[str, Any], dict[str, list[Claim]]]:
    """*model* without its provenance lines, and their claims by field."""
    kept: list[str] = []
    claims: dict[str, list[Claim]] = {}
    for line in model["comment"].split("\n"):
        found = read_provenance_comment_line(line)
        if found is None:
            kept.append(line)
            continue
        for part in found.parts:
            field, _, text = part.partition(": ")
            entry = found.entry(text)
            assert isinstance(entry, ParsedClaim), (field, text)
            assert not entry.problems, (field, text)
            claims.setdefault(field, []).append(entry.claim)
    return {**model, "comment": "\n".join(kept)}, claims


def _sourceless(claim: Claim) -> Claim:
    assert claim.source is not None
    source = dataclasses.replace(claim.source, label="", container=None)
    return dataclasses.replace(claim, source=source)


def test_routes_differ_only_in_the_source_they_name(tmp_path: Path) -> None:
    wheel = write_model_wheel(
        tmp_path / "dist", _members(), version="0.1", tags=("py3-none-any",)
    )
    copy = tmp_path / "copy" / wheel.name
    copy.parent.mkdir()
    copy.write_bytes(wheel.read_bytes())
    with zipfile.ZipFile(wheel) as zf:
        assert _MEMBER in zf.namelist()

    _, _, embedded, _, _ = embed_wheel_sbom(
        wheel,
        project_dir=_project(tmp_path / "proj"),
        creation_metadata=_CREATION,
        overrides=ConfigOverrides(offline=True),
    )
    standalone = generate_wheel_sbom(copy, creation_metadata=_CREATION, offline=True)

    project_facts, project_claims = _split(_model(embedded))
    wheel_facts, wheel_claims = _split(_model(standalone))
    assert project_facts == wheel_facts
    # Not vacuous: both routes record the model's provenance.
    assert project_claims
    assert "parameter_count" in project_claims
    assert project_claims.keys() == wheel_claims.keys()
    for field, found in project_claims.items():
        assert len(found) == len(wheel_claims[field]), field
        for here, inside in zip(found, wheel_claims[field], strict=True):
            assert here.source is not None and inside.source is not None
            assert (inside.source.label, inside.source.container) == (
                _MEMBER,
                wheel.name,
            ), field
            # The file name alone: open question OP9 of
            # working-docs/design/provenance-taxonomy/wiring-step-3/questions.md.
            assert (here.source.label, here.source.container) == (_MODEL, None)
            assert _sourceless(here) == _sourceless(inside), field
