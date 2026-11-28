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

from pathlib import PurePosixPath
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._agents import Doc
from pitloom.core.ai_metadata import AiModelMetadata, value_text
from pitloom.core.file_hash import HexDigests
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.core.tokenizer_metadata import TokenizerFile
from pitloom.export.spdx3_json import (
    Spdx3JsonExporter,
    file_hashes,
    require_spdx_id,
)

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


def _distribution_path(ai_model: AiModelMetadata, name: str) -> str:
    """The name of tokenizer file *name* in the document: beside the model
    file in its distribution (its project-relative path), else *name* alone
    (a model named on its own, whose directory is no part of the SBOM)."""
    own = ai_model.format_info.file_path_relative
    parent = PurePosixPath(own).parent if own else PurePosixPath(".")
    return (parent / name).as_posix()


def _file_element(
    tokenizer_file: TokenizerFile, name: str, doc: Doc, exporter: Spdx3JsonExporter
) -> str:
    """Add the ``software_File`` of *tokenizer_file*, named *name*, to
    *exporter*, with its measured digests when it has them (no digest is not
    no file); return its ``spdxId``."""
    creation_info, doc_name, doc_uuid = doc
    element = spdx3.software_File(
        spdxId=generate_spdx_id("File", doc_name=doc_name, doc_uuid=doc_uuid),
        name=name,
        creationInfo=creation_info,
    )
    element.software_fileKind = spdx3.software_FileKindType.file
    if tokenizer_file.sha256 is not None:
        element.verifiedUsing = file_hashes(
            HexDigests(tokenizer_file.sha256, tokenizer_file.sha512)
        )
    exporter.add_file(element)
    return require_spdx_id(element)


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
    tokenizer files of *ai_model*, sorted by name. A file already in the
    document (*file_spdx_ids*, by distribution path: a project's own file
    element) is reused. Only when *mint* (the caller's choice: a standalone
    model, ``loom model`` and ``generate_model_sbom``, whose folder is the
    subject) does any other get an element here, which joins *file_spdx_ids*
    so a second model beside the same files shares it. A project, wheel or
    build hook passes ``False``: a file its distribution does not hold is
    left out, never claimed as contained. The tokenizer facts are written
    on every route (:func:`tokenizer_hyperparameters`)."""
    if ai_model.tokenizer is None or not ai_model.tokenizer.files:
        return
    ids: list[str] = []
    for tokenizer_file in ai_model.tokenizer.files:
        name = _distribution_path(ai_model, tokenizer_file.name)
        if name not in file_spdx_ids:
            if not mint:
                continue  # not in the distribution: no claim it is
            file_spdx_ids[name] = _file_element(tokenizer_file, name, doc, exporter)
        ids.append(file_spdx_ids[name])
    if not ids:
        return
    creation_info, doc_name, doc_uuid = doc
    relationship = build_relationship(
        from_id=ai_pkg_id,
        to_ids=ids,
        rel_type=spdx3.RelationshipType.contains,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        creation_info=creation_info,
        comment=FILES_COMMENT,
    )
    if relationship:
        exporter.add_relationship(relationship)
