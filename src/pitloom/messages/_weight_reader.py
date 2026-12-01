# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model file Pitloom reads whose weights its reader does not read:
``weight-reader-missing`` (a Core ML neural network, pipeline or classical
model keeps its weights in nested layer messages, in other models or in the
operating system; a Core ML ML Program with compressed weights builds them
from data its constants do not describe). The code equals the evidence
reason of the facts left out
(:data:`pitloom.core.evidence.WEIGHT_READER_MISSING`).

See also: :mod:`pitloom.messages._model_stub` (``reader-missing``, a format
with no reader at all) and :mod:`pitloom.extract.ai_model.coreml` (the one
reader that says it).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import Line, Message

#: The model's metadata is read, its weights are not: once per model.
WEIGHT_READER_MISSING_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: no reader for the weights of "
    "this model type; parameter count not measured",
)
#: An ML Program whose weights are compressed (``constexpr_`` operations)
#: or referenced outside its constants: once per model.
WEIGHT_READER_MISSING_COMPRESSED_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: no reader for the compressed "
    "weights of this ML Program; parameter count not measured",
)
WEIGHT_READER_MISSING: Final = Message(
    code="weight-reader-missing",
    condition="missing",
    lines=(WEIGHT_READER_MISSING_LINE, WEIGHT_READER_MISSING_COMPRESSED_LINE),
    summary="A model file is read, but its weights are stored where Pitloom's "
    "reader of the format does not read them (a Core ML neural network, "
    "pipeline, tree ensemble or other classical model, or an ML Program "
    "with compressed weights; an ML Program of plain constants is counted): "
    "no parameter count is derived.",
    did="Recorded the model's own metadata, inputs and outputs, and its "
    "parameter count as not_measured, reason weight-reader-missing. One line "
    "per model; none for a Core ML file that names no model type or a type "
    "that stores no weights (identity, a feature extractor or vectoriser, a "
    "normaliser, non-maximum suppression, sound analysis preprocessing): no "
    "count, no reason.",
    effect="none",
    actor="none",
    advice="The model is listed with its metadata; only its parameter count "
    "is missing, and its entry says why. Mention it only when the user asks "
    "why the count is missing.",
    subject_key="FILE",
    since="0.26.0",
)

ENTRIES: Final = (WEIGHT_READER_MISSING,)
