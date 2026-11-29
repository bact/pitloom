# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's tokenizer in SPDX 3: its facts as ``ai_hyperparameter`` entries
and its files as ``software_File`` elements the model package ``contains``.

SPDX 3.0.1 has no relationship saying "this file is the model's tokenizer"
(format gap FG-18 in the ledger): the files are plain ``contains`` of the
package, with a comment, and the facts are hyperparameters under a
``tokenizer.`` key prefix. The precise record
(:class:`~pitloom.core.tokenizer_metadata.TokenizerInfo`) keeps more than
this writes.

One helper for every surface that builds an ``ai_AIPackage``
(:func:`pitloom.assemble.spdx3.ai.add_ai_models` for a project or wheel,
which reuses the file elements it has and mints none,
:func:`pitloom.assemble.spdx3._document_model.build_model` for ``loom model``,
which mints them): the file element of a tokenizer file comes from one
function.

See also: :mod:`pitloom.core.tokenizer_metadata`.
"""

from __future__ import annotations

from typing import Final

from pitloom.assemble.spdx3._agents import Doc
from pitloom.assemble.spdx3._ai_contained_files import (
    ContainedFile,
    add_contained_files,
)
from pitloom.core.ai_metadata import AiModelMetadata, value_text
from pitloom.export.spdx3_json import Spdx3JsonExporter

__all__ = ["add_tokenizer_files", "tokenizer_hyperparameters"]

#: The key prefix of a tokenizer fact among the ``ai_hyperparameter`` entries.
KEY_PREFIX: Final = "tokenizer."
#: The comment of the ``contains`` relationship to the tokenizer files.
FILES_COMMENT: Final = "Tokenizer files of the model"


def tokenizer_hyperparameters(ai_model: AiModelMetadata) -> list[tuple[str, str]]:
    """The tokenizer facts of *ai_model* as ``(key, text)``, each key
    ``tokenizer.<fact>``, sorted by key; none for a model with no tokenizer
    record. A fact stored under the same key in ``hyperparameters`` is left
    to it (one fact, one key)."""
    if ai_model.tokenizer is None:
        return []
    return [
        (f"{KEY_PREFIX}{name}", value_text(value))
        for name, value in ai_model.tokenizer.facts()
        if f"{KEY_PREFIX}{name}" not in ai_model.hyperparameters
    ]


def add_tokenizer_files(
    ai_model: AiModelMetadata,
    ai_pkg_id: str,
    file_spdx_ids: dict[str, str],
    doc: Doc,
    exporter: Spdx3JsonExporter,
    *,
    mint: bool,
) -> None:
    """Add one ``contains`` relationship from the package *ai_pkg_id* to the
    tokenizer files of *ai_model*, sorted by name
    (:func:`~pitloom.assemble.spdx3._ai_contained_files.add_contained_files`).
    A file already in the document (*file_spdx_ids*, by distribution path: a
    project's own file element) is reused. Only when *mint* (the caller's
    choice: a standalone model, ``loom model`` and ``generate_model_sbom``,
    whose folder is the subject) does any other get an element here, which
    joins *file_spdx_ids* so a second model beside the same files shares it. A
    project, wheel or build hook passes ``False``: a file its distribution
    does not hold is left out, never claimed as contained. The tokenizer facts
    are written on every route (:func:`tokenizer_hyperparameters`)."""
    if ai_model.tokenizer is None or not ai_model.tokenizer.files:
        return
    add_contained_files(
        [ContainedFile(f.name, f.sha256, f.sha512) for f in ai_model.tokenizer.files],
        FILES_COMMENT,
        ai_model,
        ai_pkg_id,
        file_spdx_ids,
        doc,
        exporter,
        mint=mint,
    )
