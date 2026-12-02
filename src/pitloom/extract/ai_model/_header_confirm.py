# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A second header check for a printable magic: text can open with ``GGUF``
or ``lCRF``, so off its own suffix such a file needs more than four bytes.

See also: :mod:`pitloom.extract.ai_model.reader`
(``detect_ai_model_format_from_header``, the caller).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract.ai_model.formats import crfsuite, gguf_header

_MAX_GGUF_VERSION = 0xFFFF


def _gguf_version_plausible(header: bytes) -> bool:
    """Whether bytes 4-8 of *header* are a GGUF version 1..65535, in the byte
    order the GGUF reader picks (as the ``gguf`` package spots a big-endian
    file). Text holds no NUL byte, so never passes."""
    return len(header) >= 8 and (
        1 <= gguf_header.version_and_order(header)[0] <= _MAX_GGUF_VERSION
    )


#: Format -> a second header check its magic needs when the file's suffix does
#: not name the format: these magics are printable, so text can open with one.
MAGIC_CONFIRMS: Final[dict[AiModelFormat, Callable[[bytes], bool]]] = {
    AiModelFormat.CRFSUITE: crfsuite.has_model_type,
    AiModelFormat.GGUF: _gguf_version_plausible,
}
