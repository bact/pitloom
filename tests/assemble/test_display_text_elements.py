# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every builder ends in the one display escape of a document's elements:
a creation comment with a control is escaped, and said, whichever of them
made the document.

See also: test_fragments_display_text.py (the same pass over a fragment)
and tests/test_display_escape_base_agreement.py (the surfaces).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.document import (
    build,
    build_deployed,
    build_enrichment_fragment,
    build_model,
)
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.project import ProjectMetadata
from pitloom.enrich.base import EnrichedField, EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests.warning_helpers import logged_warnings

_RLO = "\u202e"
_CREATED = CreationMetadata(
    creation_datetime="2026-01-01T00:00:00Z", creation_comment=f"by{_RLO} hand"
)
_SAID = ": invisible or bidi control characters written as \\uXXXX in creationInfo"


def _document() -> DocumentModel:
    return DocumentModel(
        project=ProjectMetadata(name="demo", version="1.0"),
        creation_metadata=_CREATED,
    )


def _enriched() -> EnrichmentResult:
    field = EnrichedField("summary", None, "s", "detected", "Source: README")
    return EnrichmentResult(source_name="readme", fields=[field])


_BUILDERS: dict[str, Callable[[], Spdx3JsonExporter]] = {
    "project": lambda: build(_document(), offline=True),
    "deployed": lambda: build_deployed(_document(), [], offline=True),
    "model": lambda: build_model(AiModelMetadata(name="m"), _CREATED),
    "enrichment": lambda: build_enrichment_fragment(
        AiModelMetadata(name="m"), [_enriched()], _CREATED
    ),
}


@pytest.mark.parametrize("builder", sorted(_BUILDERS))
def test_every_builder_escapes_the_creation_comment_and_says_so(
    builder: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        exporter = _BUILDERS[builder]()
    objects: list[Any] = list(exporter.object_set.objects)
    holders = [
        e
        for e in objects
        if isinstance(getattr(e, "creationInfo", None), spdx3.CreationInfo)
        and e.creationInfo.comment
    ]
    assert {e.creationInfo.comment for e in holders} == {"by\\u202e hand"}
    # once: the elements share it, the first by id names it
    said = [m for m in logged_warnings(caplog) if "bidi" in m]
    assert said == [f"ELEMENT={min(str(e.spdxId) for e in holders)}{_SAID}"]
