# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A source outcome Pitloom writes is checked as a claim is: one that
breaks a rule is a programming error, and nothing of it is written.

See also: :mod:`pitloom.assemble.spdx3.provenance`,
``test_model_source_outcome.py`` (the outcomes as written).
"""

from __future__ import annotations

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.provenance import (
    build_provenance_annotation,
    emit_provenance,
)
from pitloom.core import claim as cm
from pitloom.core.internal_error import InternalError
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci, _make_subject

_SOURCE = cm.SourceRef(label="m.gguf", kind="artifact-content")
_BAD = cm.SourceOutcome(source=_SOURCE, outcome="failed", reason="unheard-of")


@pytest.mark.parametrize("output_format", ["comment", "annotation", "both"])
def test_an_unregistered_reason_is_refused_and_nothing_written(
    output_format: str,
) -> None:
    exporter = Spdx3JsonExporter()
    creation = _make_ci()
    package = _make_subject(exporter, creation)
    with pytest.raises(InternalError, match="reason-not-of-outcome"):
        emit_provenance(
            package,
            {},
            creation,
            _DOC_NAME,
            _DOC_UUID,
            exporter,
            provenance_config=ProvenanceConfig(format=output_format),
            source_outcome=[_BAD],
        )
    assert not package.comment
    assert not any(isinstance(o, spdx3.Annotation) for o in exporter.object_set.objects)


def test_the_annotation_builder_refuses_it_too() -> None:
    with pytest.raises(InternalError, match="reason-not-of-outcome"):
        build_provenance_annotation(
            "urn:a", {}, _make_ci(), _DOC_NAME, _DOC_UUID, source_outcome=[_BAD]
        )


def test_a_good_outcome_first_does_not_pass_a_bad_one() -> None:
    good = cm.SourceOutcome(source=_SOURCE, outcome="failed", reason="no-reader")
    assert not cm.outcome_problems(good)
    with pytest.raises(InternalError, match="reason-not-of-outcome"):
        build_provenance_annotation(
            "urn:a", {}, _make_ci(), _DOC_NAME, _DOC_UUID, source_outcome=[good, _BAD]
        )
