# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provisional words of model provenance (the source kind
``companion-file``, the reason ``weights-unread`` and four techniques):
each reaches the comment line and the ``fields/2`` Annotation and reads
back, the checks take a correct claim and refuse a wrong pairing, and the
``minimal`` detail keeps a plain statement of a companion file. No writer
uses the words yet.

See also: tests/core/claim/test_check.py (the rules),
``working-docs/implementation/model-claims-replay.md`` (the words).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_encoders import TRANSPARENT_KINDS
from pitloom.assemble.spdx3.provenance import emit_provenance, filter_high_signal
from pitloom.core import claim as cm
from pitloom.core.claim import kind_names, outcome_names, technique_names
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claim_entry, record_claim
from pitloom.core.models import _clear_doc_counters
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci, _make_subject

_KIT = "cisco-ai-provenance-kit 1.2.0"
_MODEL = cm.SourceRef(label="model.safetensors", kind="artifact-content")
_SIDECAR = cm.SourceRef(
    label="config.json",
    kind=kind_names.KIND_COMPANION_FILE,
    location="#/model_type",
    container="my-model",
)


def _tool(
    field: str, method: cm.MethodClass, technique: str, tool: str | None = None
) -> cm.Claim:
    basis: cm.Basis = "detected" if method == "matched" else "inferred"
    return cm.Claim(
        field=field,
        source=_MODEL,
        asserter="sbom-tool",
        method=method,
        technique=technique,
        basis=basis,
        tool=tool,
    )


#: A correct claim per word, by the word, with its claim string.
_GOOD: dict[str, tuple[cm.Claim, str]] = {
    "companion-file": (
        cm.Claim(
            field="type_of_model",
            source=_SIDECAR,
            asserter="originator",
            basis="declared",
        ),
        "Source: config.json | Kind: companion-file | Location: #/model_type | "
        "Container: my-model | Asserter: originator | Basis: declared",
    ),
    "weights-unread": (
        cm.Claim(
            field="parameter_count",
            source=_MODEL,
            asserter="sbom-tool",
            method="derived",
            technique="tensor-element-sum",
            basis="not-measured",
            reason=outcome_names.REASON_WEIGHTS_UNREAD,
        ),
        "Source: model.safetensors | Kind: artifact-content | Asserter: sbom-tool | "
        "Method: derived | Technique: tensor-element-sum | Basis: not-measured | "
        "Reason: weights-unread",
    ),
    "relation-implied": (
        _tool("dataset", "synthesized", technique_names.TECHNIQUE_RELATION_IMPLIED),
        "Source: model.safetensors | Kind: artifact-content | Asserter: sbom-tool | "
        "Method: synthesized | Technique: relation-implied | Basis: inferred",
    ),
    "same-folder-grouping": (
        _tool("variant", "synthesized", technique_names.TECHNIQUE_SAME_FOLDER_GROUPING),
        "Source: model.safetensors | Kind: artifact-content | Asserter: sbom-tool | "
        "Method: synthesized | Technique: same-folder-grouping | Basis: inferred",
    ),
    "weight-comparison": (
        _tool(
            "base_model",
            "matched",
            technique_names.TECHNIQUE_WEIGHT_COMPARISON,
            tool=_KIT,
        ),
        "Source: model.safetensors | Kind: artifact-content | Asserter: sbom-tool | "
        f"Method: matched | Technique: weight-comparison | Tool: {_KIT} | "
        "Basis: detected",
    ),
    "architecture-comparison": (
        _tool(
            "base_model",
            "matched",
            technique_names.TECHNIQUE_ARCHITECTURE_COMPARISON,
            tool=_KIT,
        ),
        "Source: model.safetensors | Kind: artifact-content | Asserter: sbom-tool | "
        f"Method: matched | Technique: architecture-comparison | Tool: {_KIT} | "
        "Basis: detected",
    ),
}


def _emitted(claim: cm.Claim, detail: str) -> tuple[str | None, dict[str, object]]:
    """The comment of a package given *claim* alone, and the ``field`` map
    of its Annotation (empty: none written)."""
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    creation = _make_ci()
    package = _make_subject(exporter, creation)
    provenance: dict[str, str] = {}
    record_claim(provenance, claim)
    emit_provenance(
        package,
        provenance,
        creation,
        _DOC_NAME,
        _DOC_UUID,
        exporter,
        provenance_config=ProvenanceConfig(format="both", detail=detail),
    )
    statements = [
        json.loads(o.statement or "{}")
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Annotation)
    ]
    return package.comment, statements[0]["field"] if statements else {}


def test_every_word_with_a_case_is_provisional() -> None:
    assert len(_GOOD) == 6
    assert set(_GOOD) <= cm.PROVISIONAL  # the owner has not ruled the names


@pytest.mark.parametrize("word", sorted(_GOOD))
def test_a_word_reaches_the_comment_and_the_annotation_and_reads_back(
    word: str,
) -> None:
    claim, text = _GOOD[word]
    assert word in text
    assert not cm.claim_problems(claim)
    assert cm.claim_string(claim) == text
    comment, fields = _emitted(claim, "full")
    assert comment == f"Metadata provenance/2: {claim.field}: {text}"
    record = fields[claim.field]
    assert record == cm.claim_record(claim)
    assert word in json.dumps(record)
    # both forms read back to the claim, with no problem
    from_text = cm.parse_claim_string(text, field=claim.field)
    from_record = cm.parse_claim_record(record, field=claim.field)
    assert (from_text.claim, from_text.problems) == (claim, ())
    assert (from_record.claim, from_record.problems) == (claim, ())


def _codes(claim: cm.Claim) -> list[str]:
    return [found.code for found in cm.claim_problems(claim)]


def _of(word: str, **changes: Any) -> cm.Claim:
    return dataclasses.replace(_GOOD[word][0], **changes)


@pytest.mark.parametrize(
    ("claim", "codes"),
    [
        (_of("weight-comparison", tool=None), ["tool-missing-matched"]),
        (_of("architecture-comparison", tool=None), ["tool-missing-matched"]),
        # a comparison is a match: its class gives the basis, and the kit's
        # finding is Pitloom's, never another party's
        (_of("weight-comparison", basis="inferred"), ["tool-basis-by-method"]),
        (
            _of("weight-comparison", method="derived", basis="measured"),
            ["technique-wrong-class"],
        ),
        (
            _of("architecture-comparison", asserter="other-party"),
            ["asserter-not-tool"],
        ),
        (
            _of("relation-implied", method="derived", basis="measured"),
            ["technique-wrong-class"],
        ),
        (_of("relation-implied", basis="detected"), ["tool-basis-by-method"]),
        (
            _of("same-folder-grouping", method="matched", basis="detected", tool="t 1"),
            ["technique-wrong-class"],
        ),
        # a companion file's own statement is the originator's and declared;
        # a value Pitloom made from it is Pitloom's
        (_of("companion-file", basis="measured"), ["basis-tool-only"]),
        (_of("companion-file", asserter="sbom-tool"), ["tool-declared"]),
        (
            _of("companion-file", method="derived", technique="element-count"),
            ["asserter-not-tool"],
        ),
        # the reason goes with not-measured only, and a count is not shown
        (
            _of("weights-unread", basis="measured"),
            ["reason-not-allowed"],
        ),
        (_of("weights-unread", reason=None), ["reason-missing"]),
        (_of("weights-unread", reason="weights-not-read"), ["reason-unknown"]),
        (_of("weights-unread", value="12"), ["value-not-allowed"]),
    ],
    ids=[
        "weights-no-tool",
        "architecture-no-tool",
        "match-inferred",
        "match-as-derived",
        "match-other-party",
        "implied-as-derived",
        "implied-detected",
        "grouping-as-matched",
        "sidecar-measured",
        "sidecar-tool-declared",
        "sidecar-derived-originator",
        "reason-on-measured",
        "no-reason",
        "old-spelling",
        "reason-with-value",
    ],
)
def test_a_wrong_pairing_is_refused(claim: cm.Claim, codes: list[str]) -> None:
    assert _codes(claim) == codes
    with pytest.raises(InternalError, match=codes[0]):
        claim_entry(claim)  # so no writer can record it


def test_a_count_made_from_a_companion_file_is_the_tools() -> None:
    counted = _of(
        "companion-file",
        asserter="sbom-tool",
        method="derived",
        technique="element-count",
        basis="measured",
    )
    assert not cm.claim_problems(counted)
    assert cm.default_asserter(kind_names.KIND_COMPANION_FILE, "derived") == "sbom-tool"
    assert cm.default_asserter(kind_names.KIND_COMPANION_FILE, None) == "originator"


@pytest.mark.parametrize(
    ("outcome", "codes"),
    [
        ("partial", []),
        ("failed", ["reason-not-of-outcome"]),
        ("refused", ["reason-not-of-outcome"]),
        ("inconclusive", ["reason-not-of-outcome"]),
        ("used", ["reason-not-allowed"]),
    ],
)
def test_weights_unread_is_the_reason_of_a_partial_source_only(
    outcome: cm.Outcome, codes: list[str]
) -> None:
    """The model file was read, so it neither failed nor was refused."""
    said = cm.SourceOutcome(
        source=_MODEL, outcome=outcome, reason=outcome_names.REASON_WEIGHTS_UNREAD
    )
    assert [found.code for found in cm.outcome_problems(said)] == codes
    if not codes:
        text = cm.outcome_string(said)
        assert text == (
            "Source: model.safetensors | Kind: artifact-content | "
            "Outcome: partial | Reason: weights-unread"
        )
        back = cm.parse_outcome_string(text)
        assert (back.outcome, back.problems) == (said, ())
    assert cm.reason_class(outcome_names.REASON_WEIGHTS_UNREAD) == "not-able"


def test_minimal_keeps_a_plain_statement_of_a_companion_file() -> None:
    """A file beside a local model is not a transparent source: its plain
    statement stays at ``minimal``, as a model file's own does and unlike
    the same file read from a Hub repository."""
    assert kind_names.KIND_COMPANION_FILE not in TRANSPARENT_KINDS
    plain = _GOOD["companion-file"][0]
    assert plain.source is not None
    hub = dataclasses.replace(
        plain,
        source=dataclasses.replace(
            plain.source, kind="repository", container="https://huggingface.co/o/m"
        ),
    )
    header = dataclasses.replace(plain, source=_MODEL)
    kept = {
        name: bool(filter_high_signal({"f": claim_entry(claim)}))
        for name, claim in (("companion", plain), ("hub", hub), ("header", header))
    }
    assert kept == {"companion": True, "hub": False, "header": True}
    comment, fields = _emitted(plain, "minimal")
    assert comment is not None and "Kind: companion-file" in comment
    assert fields["type_of_model"] == cm.claim_record(plain)
    assert _emitted(hub, "minimal") == (None, {})
