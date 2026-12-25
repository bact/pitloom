# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``enrichment/2`` record of a run that read a local model card: a
``field`` map of claims, each what the element's own entry says, with its
value; and a merge keeps an ``enrichment/1`` record as it is.

See also: tests/assemble/test_annotation_provenance_annotations.py (the
builder) and tests/scripts/test_claim_schemas_enrichment.py (the schema).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import enrich_model, generate_model_sbom
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import ClaimText
from pitloom.core.claim.entry import entry_claims
from pitloom.core.config import FragmentConfig
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.legacy_entry import states_same_fact
from pitloom.core.provenance import parse_provenance_value
from pitloom.enrich.readme import ReadmeEnricher
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._author_routes import CREATED
from tests._enrichment import enrichment_records, found_fields
from tests.cli.shared import SAFETENSORS_FIXTURE

pytestmark = pytest.mark.platform  # a card written and read

_PAGE = "https://huggingface.co/datasets/org/data-two"
_CARD = f"""\
license: mit
base_model: [org/base-a, org/base-b]
base_model_relation: merge
datasets: [5, squad, '{_PAGE}']
"""
_STATED = {
    "asserter": "originator",
    "basis": "declared",
    "kind": "card",
    "source": "README.md",
}


def _write(folder: Path, card: str) -> Path:
    model = folder / "model.safetensors"
    shutil.copyfile(SAFETENSORS_FIXTURE, model)
    (folder / "README.md").write_text(f"---\n{card}---\n", encoding="utf-8")
    return model


def _model_sbom(model: Path) -> str:
    return generate_model_sbom(model, enrich=True, creation_metadata=CREATED)


def _fragment(model: Path) -> str:
    return enrich_model(model, creation_metadata=CREATED)


def _said(location: str, value: str, **more: str) -> dict[str, str]:
    return {**_STATED, "location": location, "value": value, **more}


@pytest.mark.parametrize("route", [_model_sbom, _fragment], ids=["model", "enrich"])
def test_a_card_s_record_is_a_map_of_claims(
    route: Callable[[Path], str], tmp_path: Path
) -> None:
    """Exactly these keys: no ``changes``, ``before``, ``after``, ``role``.
    An entry of the list that is no text keeps its place (``#/datasets/1``
    is the second)."""
    sbom = json.loads(route(_write(tmp_path, _CARD)))
    assert enrichment_records(sbom["@graph"]) == [
        {
            "schema": "https://bact.github.io/pitloom/provenance/enrichment/2",
            "kind": "enrichment",
            "field": {
                "license": _said("#/license", "mit"),
                "base_model": [
                    _said("#/base_model/0", "org/base-a"),
                    _said("#/base_model/1", "org/base-b"),
                ],
                "base_model_relation": _said("#/base_model_relation", "merge"),
                "dataset.squad": _said("#/datasets/1", "squad"),
                "dataset.org/data-two": _said(
                    "#/datasets/2",
                    "org/data-two",
                    method="parsed",
                    technique="url-path",
                ),
            },
        }
    ]


def _own_entry(model: AiModelMetadata, field: str) -> str:
    """The entry the element holding the value of *field* has of it."""
    head, dot, name = field.partition(".")
    if not dot:
        return model.provenance[head]
    (of,) = [ref.metadata for ref in model.datasets if ref.metadata.name == name]
    return of.provenance["name"]


@pytest.mark.parametrize(
    ("card", "number"),
    [
        (_CARD, 6),
        (f"datasets: [org/data-two, '{_PAGE}']\n", 1),
        (f"datasets: ['{_PAGE}', org/data-two]\n", 1),
    ],
    ids=["each-field", "id-then-page", "page-then-id"],
)
def test_each_claim_states_what_the_element_s_own_entry_states(
    card: str, number: int, tmp_path: Path
) -> None:
    """A dataset listed twice, by its id and its page: the first."""
    _write(tmp_path, card)
    model = AiModelMetadata(name="m")
    result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    assert len(result.fields) == number
    for added in result.fields:
        entry = _own_entry(model, added.field)
        if isinstance(entry, ClaimText):
            facts = [
                (c.source, c.asserter, c.basis, c.method, c.technique, c.note)
                for c in entry_claims(entry) or ()
            ]
            claim = added.claim
            assert (
                claim.source,
                claim.asserter,
                claim.basis,
                claim.method,
                claim.technique,
                claim.note,
            ) in facts
        else:
            assert states_same_fact(parse_provenance_value(entry), added.claim)
        assert added.claim.value


def test_the_entries_of_the_licence_and_the_datasets(
    tmp_path: Path,
) -> None:
    _write(tmp_path, _CARD)
    model = AiModelMetadata(name="m")
    ReadmeEnricher().enrich(model, model_dir=tmp_path)
    plain = "Source: README.md | Kind: card | Location: #/license"
    plain += " | Asserter: originator | Basis: declared"
    assert _own_entry(model, "license") == plain
    listed = "Source: README.md | Kind: card | Location: #/datasets/%d | "
    listed += "Asserter: originator | %sBasis: declared"
    assert _own_entry(model, "dataset.squad") == listed % (1, "")
    assert _own_entry(model, "dataset.org/data-two") == (
        listed % (2, "Method: parsed | Technique: url-path | ")
    )


@pytest.mark.parametrize(
    ("card", "held", "want"),
    [
        ("license: mit\n", AiModelMetadata(license="MIT"), []),
        ("license: '  mit '\n", AiModelMetadata(), [("license", "mit")]),
        (
            "datasets: [squad, squad, o/d]\n",
            AiModelMetadata(
                datasets=[DatasetReference("trainedOn", DatasetMetadata(name="squad"))]
            ),
            [("dataset.o/d", "o/d")],
        ),
        ("base_model: []\n", AiModelMetadata(), [("base_model", "")]),
        ("datasets: []\n", AiModelMetadata(), []),
    ],
    ids=[
        "licence-held",
        "licence-padded",
        "dataset-held",
        "no-base-stated",
        "no-dataset",
    ],
)
def test_only_what_the_run_added_is_named(
    card: str, held: AiModelMetadata, want: list[tuple[str, str]], tmp_path: Path
) -> None:
    _write(tmp_path, card)
    assert found_fields(ReadmeEnricher().enrich(held, model_dir=tmp_path)) == want


def test_a_merge_keeps_a_record_of_the_older_schema(tmp_path: Path) -> None:
    """Neither read nor converted: its statement is the fragment's."""
    model = _write(tmp_path, _CARD)
    fragment = json.loads(_fragment(model))
    old: dict[str, Any] = {
        "changes": [
            {
                "after": "mit",
                "before": None,
                "field": "license",
                "role": "declared",
                "source": "Source: README.md | Method: yaml_frontmatter",
            }
        ],
        "kind": "enrichment",
        "schema": "https://bact.github.io/pitloom/provenance/enrichment/1",
    }
    (record,) = [
        e
        for e in fragment["@graph"]
        if json.loads(e.get("statement") or "{}").get("kind") == "enrichment"
    ]
    record["statement"] = json.dumps(old, sort_keys=True, separators=(",", ":"))
    (tmp_path / "old.spdx3.json").write_text(json.dumps(fragment), encoding="utf-8")
    exporter = Spdx3JsonExporter()
    base = generate_model_sbom(model, creation_metadata=CREATED).encode()
    spdx3.JSONLDDeserializer().read(io.BytesIO(base), exporter.object_set)
    merge_fragments(tmp_path, [FragmentConfig(path="old.spdx3.json")], exporter)
    merged = [e.get("statement") for e in json.loads(exporter.to_json())["@graph"]]
    assert record["statement"] in merged
