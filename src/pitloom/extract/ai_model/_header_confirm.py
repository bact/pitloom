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

_MAX_GGUF_VERSION = 0xFFFF
_CRFSUITE_TYPE = b"FOMC"


def _gguf_version_plausible(header: bytes) -> bool:
    """Whether bytes 4-8 of *header* are a GGUF version 1..65535 as a uint32
    in either byte order (how the ``gguf`` package spots a big-endian file).
    Text holds no NUL byte, so never passes."""
    raw = header[4:8]
    return len(raw) == 4 and (
        1 <= int.from_bytes(raw, "little") <= _MAX_GGUF_VERSION
        or 1 <= int.from_bytes(raw, "big") <= _MAX_GGUF_VERSION
    )


def _crfsuite_type_plausible(header: bytes) -> bool:
    """Whether bytes 8-12 of *header* are CRFsuite's model type ``FOMC``."""
    return header[8:12] == _CRFSUITE_TYPE


#: Format -> a second header check its magic needs when the file's suffix does
#: not name the format: these magics are printable, so text can open with one.
MAGIC_CONFIRMS: Final[dict[AiModelFormat, Callable[[bytes], bool]]] = {
    AiModelFormat.CRFSUITE: _crfsuite_type_plausible,
    AiModelFormat.GGUF: _gguf_version_plausible,
}
