# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Files beside a model file that its ``ai_AIPackage`` ``contains``: one
``software_File`` each, with its measured digests, and one ``contains``
relationship with a comment saying what the files are.

The one helper for the tokenizer files
(:mod:`pitloom.assemble.spdx3._ai_tokenizer`) and the companion files of a
model file
(:class:`~pitloom.core.model_companion.CompanionFile`, the weights of an
OpenVINO IR pair and the model's other serialisations,
:func:`add_companion_files`), on every surface that builds an
``ai_AIPackage``: a project or wheel (``mint=False``) reuses the file
elements it has and mints none; ``loom model`` (``mint=True``) mints them.

SPDX 3.0.1 has no relationship saying "this file is another serialisation
of the model" and no property naming a file's model format (format gap
FG-24): such a file is a plain ``contains`` of the package, and its own
``comment`` names its format and how it was recognised
(:func:`serialisation_comment`), on both routes (a reused element without a
comment gets it). Nor can it say that a directory is the model (FG-25): the
package of a model directory ``contains`` each file in it, named by its
path from the directory's parent.

**Ids.** The tokenizer files keep the document's own series (``File-N``,
``Relationship-N``). Every companion file of a model is something the
recognised-not-read tier adds beside what a read model always listed, so its
relationships and the file elements minted for it have their own series
(:data:`COMPANION_SERIES`: ``Relationship-companion-N``,
``File-companion-N``), as ``hasVariant`` has: no other element's id moves.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import PurePosixPath
from typing import Final, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._agents import Doc
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.evidence import DECLARED
from pitloom.core.file_hash import HexDigests
from pitloom.core.model_companion import (
    DIRECTORY_ROLE,
    SERIALISATION_ROLE,
    WEIGHTS_ROLE,
    CompanionFile,
)
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.export.spdx3_json import (
    Spdx3JsonExporter,
    file_hashes,
    require_spdx_id,
)

__all__ = [
    "COMPANION_SERIES",
    "DOCUMENT_SERIES",
    "ContainedFile",
    "IdSeries",
    "add_companion_files",
    "add_contained_files",
    "serialisation_comment",
]

#: The comment of the ``contains`` relationship to the companion files, by
#: their role in the model.
_COMPANION_COMMENTS: Final = {
    WEIGHTS_ROLE: "Weights file of the model",
    SERIALISATION_ROLE: "Other serialisations of the model, not read",
    DIRECTORY_ROLE: "Files of the model directory",
}


class IdSeries(NamedTuple):
    """The ``spdxId`` prefixes of the file elements minted and of the
    ``contains`` relationships added."""

    file: str
    relationship: str


#: The document's own series: the tokenizer files.
DOCUMENT_SERIES: Final = IdSeries("File", "Relationship")
#: The companion files' own series.
COMPANION_SERIES: Final = IdSeries("File-companion", "Relationship-companion")


class ContainedFile(NamedTuple):
    """A file to list: its name beside the model file, its digests
    (lowercase hex; ``None``: not measured, the file is still there) and
    what its own element's ``comment`` says of it (``None``: nothing)."""

    name: str
    sha256: str | None = None
    sha512: str | None = None
    comment: str | None = None


#: What a serialisation of a format Pitloom reads, listed in an SBOM of one
#: model (``loom model``), is said to be: not read there, and how to read it.
_NOT_READ_HERE: Final = (
    "a format Pitloom reads, not read in this single-model SBOM "
    "(name %(file)s on its own to read it)"
)


def serialisation_comment(file: CompanionFile) -> str | None:
    """The ``comment`` of the file element of *file*: for another
    serialisation of the model, its format, that it was not read (for a
    format Pitloom reads, in this SBOM, and how to read it), and how
    the format was recognised (declared by name, or measured), and for a
    file of a serialisation directory, that directory; for a file not
    measured, why (a dangling link); ``None`` for any other companion
    file."""
    unmeasured = None if file.unmeasured is None else f"not measured: {file.unmeasured}"
    found = file.serialisation
    if found is None:
        return None if unmeasured is None else unmeasured[0].upper() + unmeasured[1:]
    how = "declared by its name" if found.evidence == DECLARED else "measured"
    unread = (
        _NOT_READ_HERE % {"file": "the model file" if found.part_of else "this file"}
        if found.readable
        else "not read"
    )
    what = (
        f"another serialisation of the model, format {found.model_format}, "
        f"{unread}; recognised by {found.basis} ({how})"
    )
    if found.part_of is not None:
        what = f"Weights file of {found.part_of}, {what}"
    elif found.directory is not None:
        what = f"File of {found.directory}, {what}"
    else:
        what = what[0].upper() + what[1:]
    return what if unmeasured is None else f"{what}; {unmeasured}"


def _distribution_path(ai_model: AiModelMetadata, name: str) -> str:
    """The name of the file *name* in the document: beside the model file in
    its distribution (its project-relative path), else *name* alone (a model
    named on its own, whose directory is no part of the SBOM)."""
    own = ai_model.format_info.file_path_relative
    parent = PurePosixPath(own).parent if own else PurePosixPath(".")
    return (parent / name).as_posix()


def _file_element(
    contained: ContainedFile,
    name: str,
    doc: Doc,
    exporter: Spdx3JsonExporter,
    prefix: str,
) -> str:
    """Add the ``software_File`` of *contained*, named *name*, its id of the
    series *prefix*, to *exporter*, with its measured digests when it has
    them (no digest is not no file); return its ``spdxId``."""
    creation_info, doc_name, doc_uuid = doc
    element = spdx3.software_File(
        spdxId=generate_spdx_id(prefix, doc_name=doc_name, doc_uuid=doc_uuid),
        name=name,
        creationInfo=creation_info,
    )
    element.software_fileKind = spdx3.software_FileKindType.file
    if contained.comment is not None:
        element.comment = contained.comment
    if contained.sha256 is not None:
        element.verifiedUsing = file_hashes(
            HexDigests(contained.sha256, contained.sha512)
        )
    exporter.add_file(element)
    return require_spdx_id(element)


def _comment_on(spdx_id: str, comment: str, exporter: Spdx3JsonExporter) -> None:
    """Give the file element *spdx_id* of *exporter* the *comment*, unless it
    has one (a reused element's own comment stays)."""
    element = exporter.object_set.find_by_id(spdx_id)
    if isinstance(element, spdx3.software_File) and element.comment is None:
        element.comment = comment


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def add_contained_files(
    files: Sequence[ContainedFile],
    comment: str,
    ai_model: AiModelMetadata,
    ai_pkg_id: str,
    file_spdx_ids: dict[str, str],
    doc: Doc,
    exporter: Spdx3JsonExporter,
    *,
    mint: bool,
    series: IdSeries = DOCUMENT_SERIES,
) -> None:
    """Add one ``contains`` relationship, with *comment*, from the package
    *ai_pkg_id* to *files*, in the order given, its id and those of the
    file elements minted here of *series*. A file already in the
    document (*file_spdx_ids*, by distribution path: a project's own file
    element) is reused. Only when *mint* does any other get an element here,
    which joins *file_spdx_ids* so a second model beside the same files shares
    it; otherwise a file the distribution does not hold is left out, never
    claimed as contained. A file's *comment*, when it has one, is its
    element's (a reused element keeps a comment it has)."""
    ids: list[str] = []
    for contained in files:
        name = _distribution_path(ai_model, contained.name)
        if name not in file_spdx_ids:
            if not mint:
                continue  # not in the distribution: no claim it is
            file_spdx_ids[name] = _file_element(
                contained, name, doc, exporter, series.file
            )
        elif contained.comment is not None:
            _comment_on(file_spdx_ids[name], contained.comment, exporter)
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
        id_suffix=series.relationship,
        comment=comment,
    )
    if relationship:
        exporter.add_relationship(relationship)


def add_companion_files(
    ai_model: AiModelMetadata,
    ai_pkg_id: str,
    file_spdx_ids: dict[str, str],
    doc: Doc,
    exporter: Spdx3JsonExporter,
    *,
    mint: bool,
) -> None:
    """:func:`add_contained_files` for the companion files of *ai_model*,
    one relationship per role (the weights of an OpenVINO IR pair, the
    model's other serialisations), sorted by role then name, in their own
    id series (:data:`COMPANION_SERIES`)."""
    for role in sorted({file.role for file in ai_model.companion_files}):
        files = sorted(
            (file for file in ai_model.companion_files if file.role == role),
            key=lambda file: file.name,
        )
        add_contained_files(
            [
                ContainedFile(
                    file.name, file.sha256, file.sha512, serialisation_comment(file)
                )
                for file in files
            ],
            _COMPANION_COMMENTS.get(role, "Files of the model"),
            ai_model,
            ai_pkg_id,
            file_spdx_ids,
            doc,
            exporter,
            mint=mint,
            series=COMPANION_SERIES,
        )
