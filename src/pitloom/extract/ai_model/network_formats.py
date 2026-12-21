# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The model formats Pitloom reads that store a network's weights or graph,
as against an array or a classical model (NumPy, fastText, CRFsuite).

The set grows with each reader of a network format: a format that gains a
reader is added here by hand when it stores a network (the new-format
checklist of ``docs/ai-model-formats.md`` asks it). A format with no reader
is in no set here.

See also: :mod:`pitloom.extract._model_variants` (the variant rule, which
relates only files of these formats) and
:mod:`pitloom.extract.ai_model.format_roles` (the rulings about formats with
no reader; :data:`~pitloom.extract.ai_model.format_roles.
SELF_DESCRIBING_FORMATS` keeps GGUF out of a folder's set before this set
is asked).
"""

from __future__ import annotations

from typing import Final

from pitloom.core.ai_metadata import AiModelFormat

__all__ = ["NETWORK_FORMATS"]

#: The formats Pitloom reads that store a network's weights or graph.
NETWORK_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.COREML,
        AiModelFormat.GGUF,
        AiModelFormat.HDF5,
        AiModelFormat.KERAS,
        AiModelFormat.ONNX,
        AiModelFormat.PYTORCH,
        AiModelFormat.PYTORCH_PT2,
        AiModelFormat.SAFETENSORS,
        AiModelFormat.TFLITE,
    }
)
