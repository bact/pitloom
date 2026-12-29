# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the ``minimal`` detail filter keeping a claim another kept
claim names in ``Agrees``, so that no name dangles.

See also: :mod:`pitloom.assemble.spdx3._provenance_agrees`,
``tests/assemble/test_provenance_minimal_claims.py`` (the rule it extends).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_agrees import with_agreed_claims
from pitloom.assemble.spdx3._provenance_minimal import (
    comment_provenance,
)
from pitloom.assemble.spdx3.provenance import emit_provenance, filter_high_signal
from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.models import _clear_doc_counters
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._claim_entries import file_entry

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci, _make_subject

#: The card's plain statement of ``base_model``: dropped at ``minimal``.
_CARD = cm.Claim(
    field="base_model",
    source=cm.SourceRef(label="README.md", kind=cm.KIND_CARD, location="#/base_model"),
    asserter=cm.ORIGINATOR,
    basis=cm.DECLARED,
    value="acme/base",
)
#: What ``Agrees`` records of :data:`_CARD`, as the kit writes it.
_NAMES_CARD = cm.Agreeing(
    source="README.md", kind=cm.KIND_CARD, asserter=cm.ORIGINATOR, basis=cm.DECLARED
)
#: A weight comparison, kept at ``minimal``, agreeing with the card.
_MATCH = cm.Claim(
    field="base_model_match",
    source=cm.SourceRef(label="m.safetensors", kind=cm.KIND_ARTIFACT_CONTENT),
    asserter=cm.SBOM_TOOL,
    method=cm.MATCHED,
    tool="kit 1.2.0",
    basis=cm.DETECTED,
    agrees=(_NAMES_CARD,),
    value="acme/base",
)
#: A plain statement of a manifest no claim names.
_OTHER = cm.Claim(
    field="name",
    source=cm.SourceRef(label="pyproject.toml", kind="manifest", location="name"),
    asserter=cm.ORIGINATOR,
    basis=cm.DECLARED,
    value="ft",
)


def _provenance(match: cm.Claim = _MATCH) -> dict[str, str]:
    return {
        "base_model": claims_entry(_CARD),
        "base_model_match": claims_entry(match),
        "name": claims_entry(_OTHER),
    }


def test_minimal_keeps_the_claim_agrees_names_and_drops_an_unnamed_one() -> None:
    provenance = _provenance()
    kept = filter_high_signal(provenance)
    assert list(kept) == ["base_model", "base_model_match"]
    assert kept["base_model"] is provenance["base_model"]


def test_minimal_drops_the_card_claim_when_nothing_agrees() -> None:
    match = dataclasses.replace(_MATCH, agrees=())
    assert list(filter_high_signal(_provenance(match))) == ["base_model_match"]


#: An ``Agrees`` entry that differs from the card's claim in one facet: it
#: names no claim, and the card's claim is dropped.
_MISNAMED: dict[str, dict[str, Any]] = {
    "label": {"source": "LICENSE"},
    "kind": {"kind": cm.KIND_MANIFEST},
    "asserter": {"asserter": cm.OTHER_PARTY},
    # An unset facet names any: an originator has no other basis.
    "basis": {"asserter": None, "basis": cm.DETECTED},
    "method": {"method": cm.MATCHED},
    "technique": {"technique": "weight-comparison"},
    "tool": {"tool": "kit 1.2.0"},
}


@pytest.mark.parametrize("facet", sorted(_MISNAMED))
def test_an_agrees_naming_another_claim_keeps_nothing_more(facet: str) -> None:
    entry = dataclasses.replace(_NAMES_CARD, **_MISNAMED[facet])
    match = dataclasses.replace(_MATCH, agrees=(entry,))
    assert list(filter_high_signal(_provenance(match))) == ["base_model_match"]


def test_an_agrees_of_the_label_alone_names_the_claim() -> None:
    """The claim string writes the label alone; read back, it names the
    claim of that source."""
    match = dataclasses.replace(_MATCH, agrees=(cm.Agreeing(source="README.md"),))
    text = cm.ClaimText(cm.claim_string(match))
    provenance = {**_provenance(), "base_model_match": text}
    assert list(filter_high_signal(provenance)) == ["base_model", "base_model_match"]


def test_a_claim_kept_for_agrees_keeps_the_claim_it_names() -> None:
    """A named claim that names another keeps that one too."""
    card = dataclasses.replace(
        _CARD,
        agrees=(cm.Agreeing(source="pyproject.toml", kind=cm.KIND_MANIFEST),),
    )
    provenance = {**_provenance(), "base_model": claims_entry(card)}
    assert list(filter_high_signal(provenance)) == list(provenance)


def test_a_claim_with_no_source_is_never_named() -> None:
    """The filter keeps a claim with no source itself; offered as dropped,
    no ``Agrees`` names it."""
    plain = dataclasses.replace(_CARD, source=None)
    provenance: dict[str, str] = {
        "x": ClaimEntry.of((plain,)),
        "m": claims_entry(_MATCH),
    }
    assert with_agreed_claims(provenance, {"m": provenance["m"]}) == {
        "m": provenance["m"]
    }


@pytest.mark.parametrize("detail", ["minimal", "full"])
def test_the_statement_holds_the_named_claim_at_each_detail(detail: str) -> None:
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    emit_provenance(
        subject=_make_subject(exporter, ci),
        provenance=_provenance(),
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
        provenance_config=ProvenanceConfig(format="annotation", detail=detail),
    )
    (annotation,) = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Annotation)
    ]
    fields = set(json.loads(annotation.statement or "")["field"])
    named = {"base_model", "base_model_match"}
    assert fields == (named if detail == "minimal" else named | {"name"})


@pytest.mark.parametrize("named", [True, False], ids=["named", "unnamed"])
def test_the_comment_line_holds_the_named_claim(named: bool) -> None:
    """The comment form keeps what ``minimal`` keeps, at every detail."""
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    subject = _make_subject(exporter, ci)
    match = _MATCH if named else dataclasses.replace(_MATCH, agrees=())
    emit_provenance(
        subject=subject,
        provenance=_provenance(match),
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
        provenance_config=ProvenanceConfig(format="comment", detail="full"),
    )
    comment = subject.comment or ""
    assert "base_model_match: " in comment
    assert ("base_model: Source: README.md" in comment) is named
    assert "name: Source: pyproject.toml" not in comment


def test_an_old_form_entry_kept_beside_names_nothing() -> None:
    legacy = file_entry("LICENSE")
    match = dataclasses.replace(_MATCH, agrees=())
    provenance = {**_provenance(match), "license": legacy}
    assert list(filter_high_signal(provenance)) == ["base_model_match", "license"]


#: A dependency's pin, which a lock file agrees with.
_PIN = cm.Claim(
    field="version",
    source=cm.SourceRef(
        label="pyproject.toml", kind=cm.KIND_MANIFEST, location="project.dependencies"
    ),
    asserter=cm.ORIGINATOR,
    basis=cm.DECLARED,
    agrees=(cm.Agreeing(source="poetry.lock", kind=cm.KIND_LOCK_FILE),),
)


@pytest.mark.parametrize("keep", [filter_high_signal, comment_provenance])
@pytest.mark.parametrize(
    ("field", "agrees", "kept"),
    [
        ("version", True, ["version"]),
        ("version", False, []),
        ("base_model", True, ["base_model"]),
        ("description", True, []),
        ("license", True, ["license"]),
        ("license", False, []),
    ],
)
def test_a_plain_claim_with_agrees_is_kept_of_some_fields_alone(
    keep: Callable[[dict[str, str]], dict[str, str]],
    field: str,
    agrees: bool,
    kept: list[str],
) -> None:
    """The entry alone: not another entry of the lock file or the manifest."""
    claim = dataclasses.replace(_PIN, field=field)
    if not agrees:
        claim = dataclasses.replace(claim, agrees=())
    provenance: dict[str, str] = {
        field: claims_entry(claim),
        "name": claims_entry(_OTHER),
    }
    assert list(keep(provenance)) == kept
