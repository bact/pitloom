# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model in a format Pitloom recognises and has no reader for:
``no-reader``. Its source outcome in the SBOM is ``failed`` with the
reason ``no-reader``.

See also: :mod:`pitloom.extract._unread_entry` and
:mod:`pitloom.extract._model_directory` (which say it) and
:mod:`pitloom.messages._model_stub` (the other format-only entries).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import Line, Message

#: A model file of a recognised format Pitloom has no reader for.
NO_READER_FILE_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: no reader for this format; "
    "listed by its file and hashes; no fact taken from its content",
)
#: The same, for a model that is a directory (a Core ML ``.mlpackage``).
NO_READER_DIRECTORY_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: no reader for this format, a "
    "directory; listed by the files in it and their hashes; no fact taken "
    "from its content",
)
#: A model directory of a format Pitloom reads where it is one directory on
#: disk, found where it is not (a wheel, a build's force-include).
NO_READER_DIRECTORY_NOT_ON_DISK_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: a model directory of this format "
    "is read only as one directory on disk; listed by the files in it and "
    "their hashes; no fact taken from its content",
)
#: A model file of such a format where no file is listed (``loom enrich``,
#: whose fragment holds no file of the model).
NO_READER_FILE_UNLISTED_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: no reader for this format; no "
    "fact taken from its content",
)
#: The same, for a model that is a directory: no file in it is read.
NO_READER_DIRECTORY_UNLISTED_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: no reader for this format, a "
    "directory; no fact taken from its content, the files in it not read",
)
NO_READER: Final = Message(
    code="no-reader",
    condition="no-reader",
    lines=(
        NO_READER_FILE_LINE,
        NO_READER_DIRECTORY_LINE,
        NO_READER_DIRECTORY_NOT_ON_DISK_LINE,
        NO_READER_FILE_UNLISTED_LINE,
        NO_READER_DIRECTORY_UNLISTED_LINE,
    ),
    summary="A model file is in a format Pitloom recognises (Flax, "
    "OpenVINO IR, rust_model.ot) and has no reader for, or a "
    "model is a directory in such a format (a compiled Core ML .mlmodelc, a "
    "TensorFlow SavedModel, an Orbax checkpoint), or a Core ML .mlpackage in "
    "a wheel or put together from several directories by a build: no weight, "
    "tensor type or format metadata is parsed.",
    did="Listed the model by its file name, format and measured hashes (a "
    "directory: by its name, format and each file in it with its measured "
    "hashes), with what the config and tokenizer files beside it on disk "
    "state, and took no fact from its content. Its source outcome in the "
    "SBOM is failed, with the reason no-reader. No install and no option "
    "changes that. One line per model. loom enrich, whose fragment holds no "
    "file of the model, lists none: it reads and hashes no file of a model "
    "directory and no file beside the model, and its line says no fact was "
    "taken.",
    effect="thinner",
    actor="none",
    advice="The model is listed without what only its content states "
    "(parameter count, tensor types, the format's own metadata), and its "
    "source outcome says so; the config and tokenizer files beside it on "
    "disk are read as for any other format. Mention it only when the user "
    "asks why those "
    "facts are missing; no library or flag reads the format. A Core ML "
    ".mlpackage is read from disk: they can name its directory (loom model "
    "DIR).",
    subject_key="FILE",
    since="0.26.0",
)

ENTRIES: Final = (NO_READER,)
