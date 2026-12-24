# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The line that says a model file named on its own is in a model directory
Pitloom reads: a Core ML specification in its ``.mlpackage``, whose weights
are another file of it.

See also: :mod:`pitloom.extract._model_named` (the caller).
"""

from __future__ import annotations

import logging
from pathlib import Path

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract._model_directory_disk import (
    model_directory_name,
    parent_folder,
    recognise_on_disk,
)
from pitloom.extract.ai_model.directory_formats import (
    READ_DIRECTORY_FORMATS,
    bundle_format,
)
from pitloom.messages import emit
from pitloom.messages.model_formats import (
    NAMED_IN_DIRECTORY_LINE,
    SERIALISATION_AMBIGUOUS_IN_DIRECTORY,
)

__all__ = ["say_in_directory"]

log = logging.getLogger(__name__)


def say_in_directory(path: Path, shown: str | None, fmt: AiModelFormat) -> None:
    """Say, in one ``INFO:``, that the file *path* of *fmt*, named on its
    own (*shown*) and read as its own model, is in a model directory Pitloom
    reads (a Core ML specification in its ``.mlpackage``), by the nearest
    one; in a Git URL's clone none above it is looked at."""
    if fmt != AiModelFormat.COREML:
        return
    named = str(path) if shown is None else shown
    folder = parent_folder(path)
    while folder is not None:
        name = model_directory_name(folder)
        if bundle_format(name) in READ_DIRECTORY_FORMATS:
            found = recognise_on_disk(folder, name)
            if found is not None:
                emit(
                    log,
                    SERIALISATION_AMBIGUOUS_IN_DIRECTORY,
                    logging.INFO,
                    line=NAMED_IN_DIRECTORY_LINE,
                    file=named,
                    format=found.model_format,
                    files=name,
                )
                return
        folder = parent_folder(folder)
