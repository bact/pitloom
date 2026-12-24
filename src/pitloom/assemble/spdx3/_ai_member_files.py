# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The member files of a model (:class:`~pitloom.core.model_member.MemberFile`:
the weights of an OpenVINO IR pair, the model's other serialisations, the
files of a model directory, the configuration and tokenizer files beside
it) as ``software_File`` elements that its
``ai_AIPackage`` ``contains``: one element each, with its measured digests,
and one ``contains`` relationship per role, with a comment saying what the
files are; beside it, one ``hasMetadata`` to the files that only describe
the model (:data:`METADATA_FILES`).

Every surface that builds an ``ai_AIPackage`` uses it: a project or wheel
(``mint=False``) reuses the file elements it has and mints none;
``loom model`` (``mint=True``) mints them.

SPDX 3.0.1 has no relationship saying "this file is another serialisation
of the model" and no property naming a file's model format (format gap
FG-32): such a file is a plain ``contains`` of the package, and its own
``comment`` names its format (:func:`member_comment`), on both routes (a
reused element without a comment gets it). Nor can it say that a directory
is the model (FG-33): the package of a model directory ``contains`` each
file in it, named by its path from the directory's parent. And no
relationship says that a file is a model's configuration or its tokenizer
(FG-34): such a file beside the model is a plain ``contains`` of the
package too, and a configuration file its ``hasMetadata`` ("Every `to`
Element is metadata about the `from` Element").

**Ids.** A member file's relationships, and the file elements minted for
it, have their own series (``Relationship-member-N``, ``File-member-N``;
``Relationship-metadata-N`` for ``hasMetadata``), so a model with member
files moves no other element's id. A file an ID registry holds an id for
(*held_ids*: ``loom model`` looks its files up as a project does) has that
one, and its number of the series is left out, so finding it moves no other
file's id. A number the registry holds is never minted: the files after it
move on.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._agents import Doc
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.file_hash import HexDigests
from pitloom.core.model_member import (
    COMPANION_ROLE,
    DIRECTORY_ROLE,
    LINK_OUT_OF_FOLDER,
    SERIALISATION_ROLE,
    WEIGHTS_ROLE,
    MemberFile,
)
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.export.spdx3_json import (
    Spdx3JsonExporter,
    file_hashes,
    require_spdx_id,
)
from pitloom.extract.ai_model.hf_config import CONFIG_FILE, GENERATION_CONFIG_FILE

__all__ = ["METADATA_FILES", "add_member_files", "member_comment"]

#: The comment of the ``contains`` relationship to the member files, by
#: their role in the model.
_ROLE_COMMENTS: Final = {
    WEIGHTS_ROLE: "Weights file of the model",
    SERIALISATION_ROLE: "Other serialisations of the model, not read",
    DIRECTORY_ROLE: "Files of the model directory",
    COMPANION_ROLE: "Configuration and tokenizer files of the model",
}

#: The files beside a model (role ``companion``), by exact name, that only
#: describe the model: metadata about it. Not ``tokenizer_config.json``,
#: which describes the tokenizer, nor a file of the tokenizer itself.
METADATA_FILES: Final = frozenset({CONFIG_FILE, GENERATION_CONFIG_FILE})
#: The comment of the ``hasMetadata`` relationship to them.
_METADATA_COMMENT: Final = "Configuration files that describe the model"

#: The ``spdxId`` prefix of the file elements minted here, and the type and
#: ``spdxId`` prefix of each kind of relationship added.
_FILE_SERIES: Final = "File-member"
_NO_IDS: Final[Mapping[str, str]] = MappingProxyType({})
_CONTAINS: Final = (spdx3.RelationshipType.contains, "Relationship-member")
_HAS_METADATA: Final = (spdx3.RelationshipType.hasMetadata, "Relationship-metadata")


def member_comment(file: MemberFile) -> str | None:
    """The ``comment`` of the file element of *file*: for another
    serialisation of the model, its format and that it was not read, and
    for a file of a serialisation directory, that directory; for a file
    not measured, why (a dangling link); ``None`` for any other member
    file."""
    unmeasured = None if file.unmeasured is None else f"not measured: {file.unmeasured}"
    found = file.serialisation
    if found is None:
        return None if unmeasured is None else unmeasured[0].upper() + unmeasured[1:]
    what = f"another serialisation of the model, format {found.model_format}, not read"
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
    file: MemberFile,
    name: str,
    doc: Doc,
    exporter: Spdx3JsonExporter,
    held_id: str | None,
) -> str:
    """Add the ``software_File`` of *file*, named *name*, to *exporter*,
    with its measured digests when it has them (no digest is not no file);
    return its ``spdxId``: *held_id*, its ID registry's, when given."""
    creation_info, doc_name, doc_uuid = doc
    # Minted also when held: the next file keeps its number.
    minted = generate_spdx_id(_FILE_SERIES, doc_name=doc_name, doc_uuid=doc_uuid)
    element = spdx3.software_File(
        spdxId=held_id or minted,
        name=name,
        creationInfo=creation_info,
    )
    element.software_fileKind = spdx3.software_FileKindType.file
    comment = member_comment(file)
    if comment is not None:
        element.comment = comment
    if file.sha256 is not None:
        element.verifiedUsing = file_hashes(HexDigests(file.sha256, file.sha512))
    exporter.add_file(element)
    return require_spdx_id(element)


def _comment_on(spdx_id: str, comment: str, exporter: Spdx3JsonExporter) -> None:
    """Give the file element *spdx_id* of *exporter* the *comment*, unless it
    has one (a reused element's own comment stays)."""
    element = exporter.object_set.find_by_id(spdx_id)
    if isinstance(element, spdx3.software_File) and element.comment is None:
        element.comment = comment


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _relate(
    ai_pkg_id: str,
    to_ids: Sequence[str],
    kind: tuple[str, str],
    comment: str,
    doc: Doc,
    exporter: Spdx3JsonExporter,
) -> None:
    """Add one relationship of *kind* (its type and ``spdxId`` prefix), with
    *comment*, from the package *ai_pkg_id* to *to_ids*; none, and no id
    taken, when there is no end."""
    creation_info, doc_name, doc_uuid = doc
    relationship = build_relationship(
        from_id=ai_pkg_id if to_ids else None,
        to_ids=list(to_ids),
        rel_type=kind[0],
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        creation_info=creation_info,
        id_suffix=kind[1],
        comment=comment,
    )
    if relationship:
        exporter.add_relationship(relationship)


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _add_role(
    files: Sequence[MemberFile],
    comment: str,
    ai_model: AiModelMetadata,
    ai_pkg_id: str,
    file_spdx_ids: dict[str, str],
    doc: Doc,
    exporter: Spdx3JsonExporter,
    *,
    mint: bool,
    held_ids: Mapping[str, str] = _NO_IDS,
) -> None:
    """Add one ``contains`` relationship, with *comment*, from the package
    *ai_pkg_id* to *files*, in the order given. A file already in the
    document (*file_spdx_ids*, by distribution path: a project's own file
    element) is reused. Only when *mint* does any other get an element here,
    which joins *file_spdx_ids* so a second model beside the same files shares
    it, with its id in *held_ids* when it has one; otherwise a file the
    distribution does not hold is left out, never claimed as contained, and
    so is a link out of the model's folder (the distribution's own element
    records the content its build ships, which is no file of the model). A
    reused element keeps a comment it has.

    Of the files beside the model, those of :data:`METADATA_FILES` this
    lists also get one ``hasMetadata`` from the package."""
    ids: list[str] = []
    metadata_ids: list[str] = []
    for file in files:
        if not mint and file.unmeasured == LINK_OUT_OF_FOLDER:
            continue  # the distribution's element holds what the build ships
        name = _distribution_path(ai_model, file.name)
        if name not in file_spdx_ids:
            if not mint:
                continue  # not in the distribution: no claim it is
            file_spdx_ids[name] = _file_element(
                file, name, doc, exporter, held_ids.get(file.name)
            )
        else:
            own = member_comment(file)
            if own is not None:
                _comment_on(file_spdx_ids[name], own, exporter)
        ids.append(file_spdx_ids[name])
        if file.role == COMPANION_ROLE and file.name in METADATA_FILES:
            metadata_ids.append(file_spdx_ids[name])
    _relate(ai_pkg_id, ids, _CONTAINS, comment, doc, exporter)
    _relate(ai_pkg_id, metadata_ids, _HAS_METADATA, _METADATA_COMMENT, doc, exporter)


# pylint: disable-next=too-many-arguments
def add_member_files(
    ai_model: AiModelMetadata,
    ai_pkg_id: str,
    file_spdx_ids: dict[str, str],
    doc: Doc,
    exporter: Spdx3JsonExporter,
    *,
    mint: bool,
    held_ids: Mapping[str, str] = _NO_IDS,
) -> None:
    """List the member files of *ai_model* under its package *ai_pkg_id*:
    one ``contains`` relationship per role, the roles sorted, the files of
    one role sorted by name; and one ``hasMetadata`` to the files beside the
    model that only describe it (:data:`METADATA_FILES`). With *mint*, a file
    has its ID registry's id in *held_ids*, by its name in the model, when
    there is one."""
    for role in sorted({file.role for file in ai_model.member_files}):
        _add_role(
            sorted(
                (file for file in ai_model.member_files if file.role == role),
                key=lambda file: file.name,
            ),
            _ROLE_COMMENTS.get(role, "Files of the model"),
            ai_model,
            ai_pkg_id,
            file_spdx_ids,
            doc,
            exporter,
            mint=mint,
            held_ids=held_ids,
        )
