# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""What a library caller states of a model it hands to Pitloom is a claim of
the SBOM author's, whose source is the calling script, on every route a
model is assembled by: its base models (owner ruling R-13) and its file
format (R-33).

See also: :mod:`tests.core.test_base_model_caller` (the claims) and
:mod:`tests.core.test_model_format_entry` (a recognised format).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3.document import build_enrichment_fragment
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
)
from pitloom.core.base_model_caller import with_caller_bases
from pitloom.core.document import DocumentModel
from pitloom.core.legacy_entry import place_entry
from pitloom.core.project import ProjectMetadata
from pitloom.enrich.readme import ReadmeEnricher
from pitloom.extract.ai_model.reader import read_ai_model
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from tests._assembling import build, build_model
from tests._author_routes import CREATED
from tests._conflicts import base_candidates
from tests._model_fixtures import fixture_path, has_reader_library
from tests._wheel_models import write_model_wheel
from tests.assemble.test_enrich_base_relation import _model

pytestmark = pytest.mark.platform  # files read, the caller's path written

_CALLER = '"asserter": "sbom-author", "basis": "declared", "kind": "caller"'


def _build(model: AiModelMetadata) -> str:
    project = ProjectMetadata(name="p", version="1")
    return build(DocumentModel(project=project, ai_models=[model])).to_json()


_ROUTES: dict[str, Callable[[AiModelMetadata], str]] = {
    "model": lambda model: build_model(model, CREATED).to_json(),
    "project": _build,
}


def _statements(text: str) -> list[str]:
    graph: list[dict[str, Any]] = json.loads(text)["@graph"]
    return [e["statement"] for e in graph if e.get("type") == "Annotation"]


def _fact(text: str, name: str) -> list[str]:
    """The claims of the field *name* in each ``fields`` record."""
    values = [json.loads(statement) for statement in _statements(text)]
    fields = [value["field"] for value in values if value["kind"] == "fields"]
    return [json.dumps(field[name]) for field in fields if name in field]


@pytest.mark.parametrize("route", sorted(_ROUTES))
def test_the_caller_s_base_models_and_format(route: str) -> None:
    model = AiModelMetadata(
        name="m",
        format_info=AiModelFormatInfo(model_format=AiModelFormat.ONNX),
        base_models=["org/a", "org/b"],
    )
    text = _ROUTES[route](model)
    for field, count in (("base_model", 2), ("model_format", 1)):
        (entry,) = _fact(text, field)
        assert entry.count(_CALLER) == count, entry
        assert "test_caller_stated_facts.py" in entry
    assert '"descendantOf"' in text
    assert not model.provenance  # the caller's object is not written


@pytest.mark.parametrize("route", sorted(_ROUTES))
def test_a_caller_against_the_model_file(
    route: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The caller's base model is drawn; both are in one ``conflict/2``."""
    model = read_ai_model(_model(tmp_path, "org/a", None))
    assert not [s for s in _statements(_ROUTES[route](model)) if "conflict/2" in s]
    model.base_models = ["org/b"]
    text = _ROUTES[route](model)
    (record,) = [s for s in _statements(text) if "conflict/2" in s]
    assert '"asserter":"sbom-author"' in record
    assert "org/b" in record and "org/a" in record
    lines = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert [line for line in lines if "library caller and model source" in line]
    drawn = [e.get("name") for e in json.loads(text)["@graph"]]
    assert "org/b" in drawn and "https://huggingface.co/org/a" not in drawn
    assert "org/a" not in drawn


def test_a_card_against_the_caller(tmp_path: Path) -> None:
    """The card's base models are added to the caller's (the union), the
    relation the card states restated in the fragment of both."""
    _model(tmp_path, None, "org/a")
    model = AiModelMetadata(name="m", base_models=["org/b", "org/a"])
    result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    assert result.related_held == {1: "finetune"}
    assert model.base_models == ["org/b", "org/a"]
    text = build_model(model, CREATED, enrichment_results=[result]).to_json()
    (record,) = [s for s in _statements(text) if "conflict/2" in s]
    assert '"asserter":"sbom-author"' in record
    fragment = build_enrichment_fragment(model, [result], CREATED).to_json()
    edges = [
        e.get("comment")
        for e in json.loads(fragment)["@graph"]
        if e.get("relationshipType") == "descendantOf"
    ]
    assert edges == ["derivation: finetune"]


@pytest.mark.parametrize(
    "fmt", [AiModelFormat.GGUF, AiModelFormat.ONNX, AiModelFormat.SAFETENSORS]
)
def test_a_format_pitloom_recognised_is_no_caller_s(fmt: AiModelFormat) -> None:
    if not has_reader_library(fmt):
        pytest.skip("reader library not installed")
    path = fixture_path(fmt)
    for text in (
        generate_model_sbom(path, creation_metadata=CREATED),
        build_model(read_ai_model(path), CREATED).to_json(),
    ):
        (entry,) = _fact(text, "model_format")
        assert "sbom-tool" in entry and "caller" not in entry
    # The caller says which format to read the file as.
    told = read_ai_model(path, model_format=fmt)
    (entry,) = _fact(build_model(told, CREATED).to_json(), "model_format")
    assert _CALLER in entry


def test_a_format_set_after_reading_is_the_caller_s() -> None:
    model = read_ai_model(fixture_path(AiModelFormat.SAFETENSORS))
    model.format_info.model_format = AiModelFormat.ONNX
    (entry,) = _fact(build_model(model, CREATED).to_json(), "model_format")
    assert _CALLER in entry and "sbom-tool" not in entry


@pytest.mark.parametrize("asserter", [cm.ORIGINATOR, cm.OTHER_PARTY, cm.SBOM_TOOL])
def test_the_caller_s_claim_of_a_format_it_changed_stands(asserter: Any) -> None:
    model = read_ai_model(fixture_path(AiModelFormat.SAFETENSORS))
    model.format_info.model_format = AiModelFormat.ONNX
    source = cm.SourceRef(label="card.md", kind=cm.KIND_CARD)
    claim = cm.Claim(
        field="model_format", source=source, asserter=asserter, note="as told"
    )
    model.provenance["model_format"] = cm.claim_text(claim)
    (entry,) = _fact(build_model(model, CREATED).to_json(), "model_format")
    assert "card.md" in entry and "as told" in entry and _CALLER not in entry


@pytest.mark.parametrize("scanned", [True, False], ids=["placed", "as-read"])
def test_the_reader_s_claim_of_a_changed_format_is_replaced(scanned: bool) -> None:
    """Handed on as it is, it would say that Pitloom measured the new one."""
    if not has_reader_library(AiModelFormat.HDF5):
        pytest.skip("h5py is not installed")
    path = fixture_path(AiModelFormat.HDF5)
    model = read_ai_model(path)
    held = model.provenance["model_format"]
    assert "Method: derived" in held and "Basis: measured" in held
    if scanned:
        model.provenance["model_format"] = place_entry(
            held, path.name, path.name, cm.SourceRef(label="demo/m", container="demo")
        )
        assert model.provenance["model_format"] != held
    model.format_info.model_format = AiModelFormat.ONNX
    (entry,) = _fact(build_model(model, CREATED).to_json(), "model_format")
    assert _CALLER in entry and "measured" not in entry


def test_base_models_set_on_a_scanned_model_differ_from_the_scan_s(
    tmp_path: Path,
) -> None:
    """The scan marks what it read once its claims name the file as listed
    in its wheel, so the difference cites those."""
    held = _model(tmp_path, "org/a", None).read_bytes()
    wheel = write_model_wheel(tmp_path, {"demo/m.gguf": held})
    # pylint: disable-next=unbalanced-tuple-unpacking
    (model,) = scan_wheel_for_ai_models(
        wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=10**9, trust=True
    )
    assert with_caller_bases(model) is model
    stated = model.provenance["base_model"]
    assert "demo/m.gguf" in stated
    model.base_models = ["org/z"]
    sources = [c.get("source", "") for c in base_candidates(with_caller_bases(model))]
    assert sources[1:] == [stated]
