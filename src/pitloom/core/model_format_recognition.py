# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How Pitloom recognised the format of a model file or directory: the
result of the recognition, carried with the model so the claim of its
format is made without reading the file again.

Four rules, from the strongest evidence to the weakest:

==============  ===============================================  =========
Rule            What decided the format                          Example
==============  ===============================================  =========
``signature``   the file's own bytes: a magic, a header that     GGUF,
                only the format writes, an identifier at a       Safetensors,
                fixed offset, a protobuf or XML opening          TF Lite
``marker``      the bytes of one marker file in a directory      SavedModel
``suffix``      the file name's suffix; its bytes, when          ``.onnx``,
                checked, show only a generic container           ``.keras``
``file-name``   the exact file name a format's convention        ``rust_model.ot``
                gives it, its bytes showing a generic container
==============  ===============================================  =========

See also: :mod:`pitloom.extract.ai_model.format_recognition` (the
recogniser of a file), :mod:`pitloom.extract.ai_model.directory_formats`
(of a directory) and :mod:`pitloom.core.model_format_entry` (the claim).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from pitloom.core._ai_model_format import AiModelFormat

__all__ = [
    "BY_FILE_NAME",
    "BY_MARKER",
    "BY_SIGNATURE",
    "BY_SUFFIX",
    "MESSAGEPACK_MAP",
    "PICKLE",
    "ZIP_ARCHIVE",
    "FormatRecognition",
]

#: The format told by the file's own bytes.
BY_SIGNATURE: Final = "signature"
#: The format of a directory told by the bytes of one marker file in it.
BY_MARKER: Final = "marker"
#: The format told by the file name's suffix.
BY_SUFFIX: Final = "suffix"
#: The format told by the exact file name its convention gives the file.
BY_FILE_NAME: Final = "file-name"

#: The generic containers a name-decided format's bytes are checked for.
ZIP_ARCHIVE: Final = "ZIP archive"
PICKLE: Final = "pickle"
MESSAGEPACK_MAP: Final = "MessagePack map"


@dataclass(frozen=True)
class FormatRecognition:
    """The format a model file or directory was recognised as, and how.

    Attributes:
        model_format: The format recognised.
        rule: :data:`BY_SIGNATURE`, :data:`BY_MARKER`, :data:`BY_SUFFIX` or
            :data:`BY_FILE_NAME`.
        container: For a format a name decided, the generic container its
            bytes were seen to open (:data:`ZIP_ARCHIVE`, :data:`PICKLE`,
            :data:`MESSAGEPACK_MAP`); ``None`` when no byte was checked
            beyond a file's not being empty.
        marker: For :data:`BY_MARKER`, the marker file's name in the
            directory, spelt exactly.
        name_needed: For :data:`BY_SIGNATURE`, whether the file's name took
            part as well as its bytes: a signature checked under its suffix
            only (Core ML ``.mlmodel``), an OpenVINO ``.xml`` with its
            ``.bin`` beside it, a printable magic its own suffix let stand
            unconfirmed (GGUF, CRFsuite). A rule a name decides always
            needs it.
    """

    model_format: AiModelFormat
    rule: str
    container: str | None = None
    marker: str | None = None
    name_needed: bool = False
