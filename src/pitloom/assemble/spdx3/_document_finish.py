# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The last step every SBOM builder takes on its document.

See also: :mod:`pitloom.assemble.spdx3.document` (a project's
:func:`~pitloom.assemble.spdx3.document.build`),
:mod:`pitloom.assemble.spdx3._document_model` (a model's and an enrichment
fragment's) and :mod:`pitloom.assemble.spdx3._document_deployed` (an
environment's), which each call :func:`finish_built_document`.
"""

from __future__ import annotations

from pitloom.assemble.spdx3._display_text_elements import escape_built_display_text
from pitloom.assemble.spdx3._fragments_relationships import amend_relationships
from pitloom.export.spdx3_json import Spdx3JsonExporter


def finish_built_document(exporter: Spdx3JsonExporter) -> Spdx3JsonExporter:
    """Finish the document one build put in *exporter*, in place: each
    relationship it states twice folded by the rule a fragment merge
    applies
    (:func:`~pitloom.assemble.spdx3._fragments_relationships.amend_relationships`),
    then its display text escaped
    (:func:`~pitloom.assemble.spdx3._display_text_elements.escape_built_display_text`).
    Returns *exporter*."""
    amend_relationships(exporter, merge=False)
    return escape_built_display_text(exporter)
