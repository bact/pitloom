# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Bounds on an ONNX file before the ``onnx`` package parses it, which makes an
object of each message and string in it.

See also: :mod:`pitloom.extract.ai_model.formats.onnx_count` (the count),
:mod:`pitloom.extract.ai_model.onnx` and
:mod:`pitloom.extract.ai_model.onnx_external` (the callers).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from pitloom.core.internal_error import reraise_internal
from pitloom.extract.ai_model._mapped_file import mapped
from pitloom.extract.ai_model.formats import LimitExceeded, Limits, Malformed
from pitloom.extract.ai_model.formats.onnx_count import count_onnx
from pitloom.extract.ai_model.limits import ModelOverCap
from pitloom.messages.files import Cap

__all__ = ["BYTES_PER_STRING", "ONNX_LIMITS", "load_onnx"]

#: A file of over ``max_onnx_strings`` may hold one string for each
#: :data:`BYTES_PER_STRING` of it: a tree ensemble, which states a word for each
#: node, has one for 40.
ONNX_LIMITS = Limits()
BYTES_PER_STRING = 12

# The cap each bound is said as: unit and name.
_CAPS = {
    "max_onnx_messages": ("entry", "ONNX-message"),
    "max_onnx_strings": ("entry", "ONNX-string"),
}


def load_onnx(onnx: Any, model_path: Path) -> Any:
    """The model at *model_path* as the package *onnx* loads it, the files that
    its tensors are kept in left unread.

    Raises:
        ModelOverCap: It holds more messages or strings than
            :data:`ONNX_LIMITS` allows a file of its size; it is not parsed.
        Exception: As ``onnx.load``, for a file that cannot be read or parsed.
    """
    limits = ONNX_LIMITS
    try:
        with mapped(model_path, "ONNX") as data:
            strings = max(limits.max_onnx_strings, len(data) // BYTES_PER_STRING)
            limits = replace(limits, max_onnx_strings=strings)
            count_onnx(data, limits)
    except LimitExceeded as exc:
        limit = getattr(limits, exc.bound)
        raise ModelOverCap(Cap(limit, *_CAPS[exc.bound])) from exc
    except (Malformed, ValueError) as exc:
        reraise_internal(exc)  # else the parser says it
    return onnx.load(str(model_path), load_external_data=False)
