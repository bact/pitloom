# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``emit_provenance``: format/detail dispatch, encoder
pluggability, and the high-signal filter used at minimal detail.

See also: test_annotation_provenance_core.py,
test_annotation_provenance_annotations.py -- the siblings covering value
parsing, encoders and the structured Annotation builders.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import _provenance_encoders
from pitloom.assemble.spdx3 import provenance as provenance_module
from pitloom.assemble.spdx3.provenance import (
    ProvenanceEncoder,
    build_provenance_annotation,
    emit_provenance,
    filter_high_signal,
    resolve_encoder,
)
from pitloom.core.evidence import NOT_MEASURED, evidence_segment
from pitloom.core.field_origin import field_provenance
from pitloom.core.internal_error import InternalError
from pitloom.core.models import _clear_doc_counters
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract._core_metadata import classifier_provenance
from pitloom.extract.project._setup_cfg_requirements import cfg_origin
from pitloom.messages import code_of

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci, _make_subject

# ---------------------------------------------------------------------------
# emit_provenance
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value"),
    [("format", "bogus-value"), ("detail", "verbose")],
    ids=["format", "detail"],
)
def test_a_bad_setting_fails_when_built_and_emit_refuses_one_slipped_by(
    field: str, value: str
) -> None:
    """``ProvenanceConfig`` refuses an unknown format or detail when built
    (``option-invalid``), not when provenance is first written; one set past
    that check (``object.__setattr__`` on the frozen dataclass) is a
    programming error to ``emit_provenance``, which applies nothing."""
    settings: dict[str, Any] = {field: value}
    with pytest.raises(ValueError, match=value) as caught:
        ProvenanceConfig(**settings)
    assert code_of(caught.value) == "option-invalid"

    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    pkg = _make_subject(exporter, ci)
    config = ProvenanceConfig()
    object.__setattr__(config, field, value)
    with pytest.raises(InternalError, match=value):
        emit_provenance(
            subject=pkg,
            provenance={"name": "Source: pyproject.toml | Field: project.name"},
            creation_info=ci,
            doc_name=_DOC_NAME,
            doc_uuid=_DOC_UUID,
            exporter=exporter,
            provenance_config=config,
        )
    # Nothing partially applied.
    assert pkg.comment is None
    assert not any(isinstance(o, spdx3.Annotation) for o in exporter.object_set.objects)


def test_emit_provenance_both_sets_comment_and_annotation() -> None:
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    pkg = _make_subject(exporter, ci)

    emit_provenance(
        subject=pkg,
        provenance={"name": "Source: pyproject.toml | Field: project.name"},
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
        provenance_config=ProvenanceConfig(format="both", detail="full"),
    )

    assert pkg.comment is not None
    assert "Metadata provenance" in pkg.comment
    annotations = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Annotation)
    ]
    assert len(annotations) == 1
    assert annotations[0].subject == require_spdx_id(pkg)


def test_emit_provenance_annotation_only_leaves_comment_unset() -> None:
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    pkg = _make_subject(exporter, ci)

    emit_provenance(
        subject=pkg,
        provenance={"name": "Source: pyproject.toml | Field: project.name"},
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
        provenance_config=ProvenanceConfig(format="annotation", detail="full"),
    )

    assert pkg.comment is None
    annotations = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Annotation)
    ]
    assert len(annotations) == 1


def test_emit_provenance_comment_only_creates_no_annotation() -> None:
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    pkg = _make_subject(exporter, ci)

    emit_provenance(
        subject=pkg,
        provenance={"name": "Source: pyproject.toml | Field: project.name"},
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
        provenance_config=ProvenanceConfig(format="comment", detail="full"),
    )

    assert pkg.comment is not None
    annotations = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Annotation)
    ]
    assert len(annotations) == 0


def test_emit_provenance_empty_provenance_is_a_noop() -> None:
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    pkg = _make_subject(exporter, ci)

    emit_provenance(
        subject=pkg,
        provenance={},
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
        provenance_config=ProvenanceConfig(format="both"),
    )

    assert pkg.comment is None
    annotations = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Annotation)
    ]
    assert len(annotations) == 0


def test_emit_provenance_appends_to_existing_comment() -> None:
    """A subject that already carries a comment (e.g. an ai_AIPackage with
    known_biases) keeps that text, with the provenance line appended."""
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    pkg = _make_subject(exporter, ci)
    pkg.comment = "Known biases: overrepresents English text"

    emit_provenance(
        subject=pkg,
        provenance={"name": "Source: pyproject.toml | Field: project.name"},
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
        provenance_config=ProvenanceConfig(format="comment", detail="full"),
    )

    assert pkg.comment
    assert pkg.comment.startswith("Known biases: overrepresents English text\n")
    assert "Metadata provenance: name: " in pkg.comment


# ---------------------------------------------------------------------------
# Pluggability: swapping the encoder changes contentType/statement without
# touching Annotation wiring (acceptance criterion, see
# working-docs/implementation/provenance/annotation-provenance-acceptance.md
# Section 9).
# ---------------------------------------------------------------------------


def test_swapping_encoder_changes_output_without_changing_wiring() -> None:
    # pylint: disable=too-few-public-methods

    class _FutureSchemaEncoder:
        schema_id = "future-schema/1"
        content_type = "application/ld+json"

        def encode(self, provenance: dict[str, str], outcomes: object = ()) -> str:
            del outcomes
            return json.dumps({"@context": "future", "data": provenance})

    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    pkg = _make_subject(exporter, ci)
    provenance = {"name": "Source: pyproject.toml | Field: project.name"}

    default_encoder: ProvenanceEncoder = resolve_encoder()
    default_ann = build_provenance_annotation(
        subject_spdx_id=require_spdx_id(pkg),
        provenance=provenance,
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        encoder=default_encoder,
    )

    _clear_doc_counters(_DOC_UUID + "-b")
    future_ann = build_provenance_annotation(
        subject_spdx_id=require_spdx_id(pkg),
        provenance=provenance,
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID + "-b",
        encoder=_FutureSchemaEncoder(),
    )

    assert default_ann is not None
    assert future_ann is not None
    assert default_ann.contentType == "application/json"
    assert future_ann.contentType == "application/ld+json"
    assert default_ann.statement != future_ann.statement
    # Same subject/annotationType/creationInfo wiring regardless of encoder.
    assert default_ann.subject == future_ann.subject == require_spdx_id(pkg)
    assert (
        default_ann.annotationType
        == future_ann.annotationType
        == spdx3.AnnotationType.other
    )
    assert default_ann.creationInfo is future_ann.creationInfo is ci


# ---------------------------------------------------------------------------
# High-signal filter (minimal detail boundary)
# ---------------------------------------------------------------------------


def test_filter_high_signal_drops_transparent_manifest_reads() -> None:
    prov = {
        "name": "Source: pyproject.toml | Field: project.name",
        "version": "Source: pyproject.toml | Field: project.version",
        "description": "Source: Hugging Face Hub | Field: model card",
    }
    assert filter_high_signal(prov) == {}


def test_filter_high_signal_keeps_inferred_and_detected() -> None:
    prov = {
        "name": "Source: pyproject.toml | Field: project.name",
        "copyright_text": "Source: LICENSE | Method: copyright_notice_lines",
        "license": "Source: LICENSE | Method: licenseid_detection",
    }
    kept = filter_high_signal(prov)
    assert set(kept) == {"copyright_text", "license"}


def test_filter_high_signal_drops_a_read_of_several_manifests() -> None:
    joint = "Source: setup.py, setup.cfg | Field: setup(url=...), metadata.url"
    prov = {"urls": joint, "authors": "Source: setup.py, LICENSE | Field: x"}
    assert filter_high_signal(prov) == {"authors": prov["authors"]}


@pytest.mark.parametrize(
    "note",
    [
        "Normalized-From: mit",
        "Deprecated-License-Id: GPL-2.0 (GPL-2.0-only or GPL-2.0-or-later)",
    ],
)
def test_filter_high_signal_keeps_a_licence_note_on_a_manifest_read(note: str) -> None:
    """The raw value and the deprecated-id note are evidence even when the
    source is a transparent manifest read."""
    prov = {"license": f"Source: pyproject.toml | Field: project.license | {note}"}
    assert filter_high_signal(prov) == prov


def test_filter_high_signal_keeps_evidence_on_a_transparent_source() -> None:
    """An ``Evidence:`` segment is kept even from a transparent source; the
    same entry without it is dropped."""
    base = "Source: setup.cfg | Field: metadata.name"
    negative = f"{base} | {evidence_segment(NOT_MEASURED, 'over-dataset-hash-size')}"
    assert filter_high_signal({"name": base}) == {}
    assert filter_high_signal({"name": negative}) == {"name": negative}


def test_filter_high_signal_keeps_nonmanifest_sources() -> None:
    prov = {
        "declared_constraint": "requests>=2.28.0",
        "architecture": "Source: model.safetensors | Field: __metadata__.architecture",
        "package": "Source: pipdeptree (deployed environment)",
        "note": "Phantom dependency bundled in distribution artifact",
    }
    assert filter_high_signal(prov) == prov


@pytest.mark.parametrize(
    "source",
    [
        classifier_provenance("Source: wheel metadata"),  # wheel, sdist, installed
        field_provenance(cfg_origin("metadata.classifiers"), "license"),
        "Source: setup.py | Field: setup(classifiers=...)",
        "Source: pyproject.toml | Field: project.classifiers",
        "Source: hatchling build backend | Field: project.classifiers",
    ],
)
def test_filter_high_signal_keeps_a_licence_from_classifiers(source: str) -> None:
    """A licence read from the classifiers, not the licence field, is a
    cascade choice worth recording even from a transparent manifest."""
    prov = {"license": source}
    assert filter_high_signal(prov) == prov


def test_filter_high_signal_empty_dict_returns_empty_dict() -> None:
    """Boundary case: nothing to filter, nothing raises."""
    assert filter_high_signal({}) == {}


# ---------------------------------------------------------------------------
# emit_provenance -- minimal vs full detail
# ---------------------------------------------------------------------------


def test_emit_provenance_minimal_filters_trivial_fields() -> None:
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    pkg = _make_subject(exporter, ci)

    emit_provenance(
        subject=pkg,
        provenance={
            "name": "Source: pyproject.toml | Field: project.name",
            "copyright_text": "Source: LICENSE | Method: copyright_notice_lines",
        },
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
        provenance_config=ProvenanceConfig(format="annotation", detail="minimal"),
    )
    annotations = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Annotation)
    ]
    assert len(annotations) == 1
    assert annotations[0].statement is not None
    statement = json.loads(annotations[0].statement)
    assert set(statement["legacy"]) == {"copyright_text"}


def test_emit_provenance_minimal_all_trivial_emits_nothing() -> None:
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    pkg = _make_subject(exporter, ci)

    emit_provenance(
        subject=pkg,
        provenance={"name": "Source: pyproject.toml | Field: project.name"},
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
        provenance_config=ProvenanceConfig(format="both", detail="minimal"),
    )
    assert pkg.comment is None
    assert not any(isinstance(o, spdx3.Annotation) for o in exporter.object_set.objects)


def test_emit_provenance_full_keeps_all_fields() -> None:
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    pkg = _make_subject(exporter, ci)

    emit_provenance(
        subject=pkg,
        provenance={
            "name": "Source: pyproject.toml | Field: project.name",
            "version": "Source: pyproject.toml | Field: project.version",
        },
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
        provenance_config=ProvenanceConfig(format="annotation", detail="full"),
    )
    annotations = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Annotation)
    ]
    assert annotations[0].statement is not None
    statement = json.loads(annotations[0].statement)
    assert set(statement["legacy"]) == {"name", "version"}


def test_emit_provenance_skips_comment_assignment_when_comment_builder_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Defensive guard: even though ``build_provenance_comment`` can never
    return a falsy value for the non-empty *provenance* that reaches it
    (callers already return early on an empty dict), ``emit_provenance``
    still checks before assigning ``subject.comment`` rather than
    assuming truthiness. Monkeypatch the comment builder in the namespace
    of the module that writes the comment for it to return ``None`` and
    confirm ``subject.comment`` is left untouched."""
    monkeypatch.setattr(
        _provenance_encoders, "build_provenance_comment", lambda *_args: None
    )
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    pkg = _make_subject(exporter, ci)

    emit_provenance(
        subject=pkg,
        provenance={"name": "Source: pyproject.toml | Field: project.name"},
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
        provenance_config=ProvenanceConfig(format="both", detail="full"),
    )

    assert pkg.comment is None
    annotations = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Annotation)
    ]
    assert len(annotations) == 1


def test_emit_provenance_skips_annotation_when_annotation_builder_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Same defensive-guard shape as above, for the annotation side: when
    ``build_provenance_annotation`` returns ``None``, ``emit_provenance``
    must return without calling ``exporter.add_annotation``."""
    monkeypatch.setattr(
        provenance_module,
        "build_provenance_annotation",
        lambda **_kwargs: None,
    )
    _clear_doc_counters(_DOC_UUID)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    pkg = _make_subject(exporter, ci)

    emit_provenance(
        subject=pkg,
        provenance={"name": "Source: pyproject.toml | Field: project.name"},
        creation_info=ci,
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
        provenance_config=ProvenanceConfig(format="annotation", detail="full"),
    )

    assert not any(isinstance(o, spdx3.Annotation) for o in exporter.object_set.objects)
