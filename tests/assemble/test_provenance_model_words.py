# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The words of model provenance (the source kind
``companion-file``, the reasons ``weights-undecoded`` and ``no-reader``
and four techniques): each reaches the comment line and the ``fields/2``
Annotation, or a source outcome, and reads back, the checks take a
correct claim and refuse a wrong pairing, and the ``minimal`` detail
drops a plain statement of a companion file and keeps a value Pitloom
made from one. Of these words a writer uses ``no-reader`` and
``same-folder-grouping``; every one of these words is final.

See also: tests/core/claim/test_check.py (the rules),
``working-docs/implementation/model-claims-replay/README.md`` (the words).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_minimal import (
    TRANSPARENT_KINDS,
)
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
    "weights-undecoded": (
        cm.Claim(
            field="parameter_count",
            source=_MODEL,
            asserter="sbom-tool",
            method="derived",
            technique="tensor-element-sum",
            basis="not-measured",
            reason=outcome_names.REASON_WEIGHTS_UNDECODED,
        ),
        "Source: model.safetensors | Kind: artifact-content | Asserter: sbom-tool | "
        "Method: derived | Technique: tensor-element-sum | Basis: not-measured | "
        "Reason: weights-undecoded | Reason-Class: unable",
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
            "base_model_match",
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
            "base_model_match",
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


#: The seven words; ``no-reader`` has no claim of its own (with no reader
#: no fact is taken), so its cases are the source outcome's, below.
_WORDS = frozenset({*_GOOD, "no-reader"})


def test_every_word_with_a_case_is_registered() -> None:
    assert len(_GOOD) == 6 and len(_WORDS) == 7
    # every word here is final (owner, 2026-12-17 to 2026-12-21)
    assert not _WORDS & cm.PROVISIONAL
    assert outcome_names.REASON_NO_READER == "no-reader"
    for word in ("no-reader", "weights-undecoded"):
        assert word in cm.REASONS and cm.reason_class(word) == "unable"
    assert kind_names.KIND_COMPANION_FILE in cm.SOURCE_KINDS
    for name in _WORDS - {"no-reader", "weights-undecoded", "companion-file"}:
        assert cm.TECHNIQUES_BY_NAME[name].name == name


@pytest.mark.parametrize("word", sorted(_GOOD))
def test_a_word_reaches_the_comment_and_the_annotation_and_reads_back(
    word: str,
) -> None:
    claim, text = _GOOD[word]
    assert word in text
    assert not cm.claim_problems(claim)
    assert cm.claim_string(claim) == text
    comment, fields = _emitted(claim, "full")
    # the comment line holds what ``minimal`` keeps, at every detail: a
    # plain statement of a companion file is in the Annotation only
    line = f"Metadata provenance/2: {claim.field}: {text}"
    assert comment == (None if word == "companion-file" else line)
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
            _of("weights-undecoded", basis="measured"),
            ["reason-not-allowed"],
        ),
        (_of("weights-undecoded", reason=None), ["reason-missing"]),
        (_of("weights-undecoded", reason="weights-elsewhere"), ["reason-unknown"]),
        (_of("weights-undecoded", value="12"), ["value-not-allowed"]),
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
        "unknown-reason",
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


_BUNDLE = cm.SourceRef(label="Model.mlpackage", kind="artifact-content")


@pytest.mark.parametrize(
    ("reason", "source", "outcome", "codes"),
    [
        ("weights-undecoded", _MODEL, "partial", []),
        ("weights-undecoded", _MODEL, "inconclusive", ["reason-not-of-outcome"]),
        ("weights-undecoded", _MODEL, "used", ["reason-not-allowed"]),
        ("no-reader", _BUNDLE, "failed", []),
        ("no-reader", _BUNDLE, "partial", ["reason-not-of-outcome"]),
        ("no-reader", _BUNDLE, "inconclusive", ["reason-not-of-outcome"]),
        ("no-reader", _BUNDLE, "used", ["reason-not-allowed"]),
        ("no-such-reason", _BUNDLE, "failed", ["reason-not-of-outcome"]),
        # a file the reader could not read, or one read whose one part is
        # in a form Pitloom does not interpret
        ("format-unsupported", _MODEL, "failed", []),
        ("format-unsupported", _MODEL, "partial", []),
        ("format-unsupported", _MODEL, "inconclusive", ["reason-not-of-outcome"]),
        # the neighbours stay where they were: a reader held back, a
        # library not installed, a file that is not what its format asks
        ("reader-not-run", _MODEL, "refused", []),
        ("reader-not-run", _MODEL, "partial", ["reason-not-of-outcome"]),
        ("source-malformed", _MODEL, "partial", ["reason-not-of-outcome"]),
        ("tool-missing", _MODEL, "failed", []),
        ("tool-missing", _MODEL, "partial", ["reason-not-of-outcome"]),
    ],
)
def test_each_reason_stands_on_its_own_outcome(
    reason: str, source: cm.SourceRef, outcome: cm.Outcome, codes: list[str]
) -> None:
    """A model file read that gave claims is ``partial`` when the stored
    bytes of its weights are not turned into the weights, or when one part
    of it is in a form Pitloom does not interpret; a format with no reader
    gave nothing (``failed``)."""
    said = cm.SourceOutcome(source=source, outcome=outcome, reason=reason)
    assert [found.code for found in cm.outcome_problems(said)] == codes
    if not codes:
        text = cm.outcome_string(said)
        assert text == (
            f"Source: {source.label} | Kind: artifact-content | "
            f"Outcome: {outcome} | Reason: {reason} | "
            f"Reason-Class: {cm.reason_class(reason)}"
        )
        back = cm.parse_outcome_string(text)
        assert (back.outcome, back.problems) == (said, ())


def test_the_two_reasons_are_unable_and_partial_widens_by_two() -> None:
    assert cm.reason_class(outcome_names.REASON_WEIGHTS_UNDECODED) == "unable"
    assert cm.reason_class(outcome_names.REASON_NO_READER) == "unable"
    assert cm.reason_class("reader-not-run") == "policy"  # a gate, not a lack
    # ``partial`` takes two reasons of the class's list (and an entry's,
    # which is of no list a claim may carry); ``no-reader`` is held to
    # ``failed`` and ``weights-undecoded`` to ``partial`` (owner, 2026-12-21)
    unable = set(cm.reasons_of_class("unable"))
    assert unable & set(cm.reasons_of_outcome("partial")) == {
        "weights-undecoded",
        "format-unsupported",
    }
    homes = {
        reason: {o for o in cm.OUTCOMES if reason in cm.reasons_of_outcome(o)}
        for reason in ("weights-undecoded", "format-unsupported", "no-reader")
    }
    assert homes == {
        "weights-undecoded": {"partial"},
        "format-unsupported": {"refused", "failed", "partial"},
        "no-reader": {"failed"},
    }


@pytest.mark.parametrize(
    ("reason", "outcome", "refused"),
    [
        ("no-reader", "failed", False),
        ("no-reader", "refused", True),
        ("no-reader", "partial", True),
        ("no-reader", "inconclusive", True),
        ("weights-undecoded", "partial", False),
        ("weights-undecoded", "failed", True),
        ("weights-undecoded", "refused", True),
        ("weights-undecoded", "inconclusive", True),
    ],
)
def test_the_check_holds_each_pinned_reason_to_its_outcome(
    reason: str, outcome: cm.Outcome, refused: bool
) -> None:
    """Owner, 2026-12-21: the check refuses each reason under any outcome
    but its own."""
    source = cm.SourceRef(label="model.bin", kind="artifact-content")
    said = cm.SourceOutcome(source=source, outcome=outcome, reason=reason)
    codes = [p.code for p in cm.outcome_problems(said)]
    assert codes == (["reason-not-of-outcome"] if refused else [])


def test_minimal_drops_a_plain_statement_of_a_companion_file() -> None:
    """A file beside a local model is a transparent source: its plain
    statement is dropped at ``minimal``, as the same file read from a Hub
    repository is and unlike a model file's own; a value Pitloom made from
    it (a counted vocabulary) is kept."""
    assert kind_names.KIND_COMPANION_FILE in TRANSPARENT_KINDS
    plain = _GOOD["companion-file"][0]
    assert plain.source is not None
    hub = dataclasses.replace(
        plain,
        source=dataclasses.replace(
            plain.source, kind="repository", container="https://huggingface.co/o/m"
        ),
    )
    header = dataclasses.replace(plain, source=_MODEL)
    counted = dataclasses.replace(
        plain,
        field="vocabulary_size",
        source=dataclasses.replace(
            plain.source, label="tokenizer.json", location="#/model/vocab"
        ),
        asserter="sbom-tool",
        method="derived",
        technique="element-count",
        basis="measured",
    )
    assert not cm.claim_problems(counted)
    kept = {
        name: bool(filter_high_signal({"f": claim_entry(claim)}))
        for name, claim in (
            ("companion", plain),
            ("hub", hub),
            ("header", header),
            ("counted", counted),
        )
    }
    assert kept == {
        "companion": False,
        "hub": False,
        "header": True,
        "counted": True,
    }
    assert _emitted(plain, "minimal") == (None, {})
    assert _emitted(hub, "minimal") == (None, {})
    comment, fields = _emitted(counted, "minimal")
    assert comment is not None and "Kind: companion-file" in comment
    assert "Technique: element-count" in comment
    assert fields["vocabulary_size"] == cm.claim_record(counted)
    # ``full`` keeps the plain statement, in the Annotation
    record = cm.claim_record(plain)
    assert _emitted(plain, "full") == (None, {"type_of_model": record})
