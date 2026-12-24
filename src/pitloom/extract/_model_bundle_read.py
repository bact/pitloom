# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entry of a model directory whose format has a reader (a Core ML
``.mlpackage``), on disk: one package, its files listed as every model
directory's are, with the facts its reader takes from the file in it that
is the model.

It is read by the guard a model file is
(:func:`pitloom.extract._model_file_read.read_or_stub`), the directory in
the place of the file: a read that fails or is over a limit says so in one
``WARNING:`` and leaves the entry with its files and the source outcome that
says why, and takes nothing from the files beside it, as a model file whose
read failed does not; but where its model file is a Git LFS pointer, which
is no fault of the package
(:data:`pitloom.extract._model_sidecar_facts.SOUND_UNREAD`). Those of one
read fill what its own does not state.

The file the reader takes facts from must be one the listing holds: a file
on disk that a project leaves out of its distribution, or that lies past a
cap of the walk, is no file of the model described.

See also: :mod:`pitloom.extract._model_directory` (discovery, the caller)
and :mod:`pitloom.extract.ai_model.coreml_package` (the reader).
"""

from __future__ import annotations

from collections.abc import Set
from contextlib import nullcontext
from pathlib import Path
from typing import TYPE_CHECKING

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.model_member import MemberFile
from pitloom.extract._model_file_read import read_or_stub, settled
from pitloom.extract._model_sidecar_facts import (
    beside_directory,
    fill_from_sidecars,
    fill_unread_from_sidecars,
)
from pitloom.extract.ai_model.coreml_package import only_listed
from pitloom.extract.ai_model.limits import cap_and_warn
from pitloom.extract.scan_candidates import ModelCandidate
from pitloom.logging_config import loggable

if TYPE_CHECKING:
    from pitloom.extract._model_directory import DirectoryCandidate
    from pitloom.extract._model_sidecars import SidecarCache

__all__ = ["read_bundle"]


def read_bundle(
    candidate: DirectoryCandidate,
    path: Path,
    members: list[MemberFile],
    names: Set[str] | None,
    sidecars: SidecarCache | None,
) -> AiModelMetadata:
    """The entry of the model directory *candidate*, at *path* on disk, of a
    format with a reader: its files *members*, and what is read of it.
    *names* are the paths of its listed files from the directory; ``None``
    for a caller that lists none: then no file beside it is read either."""
    fmt = candidate.model_format
    as_file = ModelCandidate(
        distribution_path=candidate.distribution_path,
        physical_path=candidate.physical_path,
        sniff=lambda: b"",  # its marker recognised it: nothing is sniffed
        materialize=lambda: nullcontext(path),
        read_path=path,
        source_label=candidate.source_label,
        container=candidate.container,
        container_note=candidate.container_note,
        disk=candidate.disk,
    )
    with only_listed(names):
        meta, reached = read_or_stub(as_file, fmt)
    meta.format_info.mark_recognised(candidate.recognition)
    meta.member_files = members
    beside = None if names is None else beside_directory(candidate)
    if reached is None:
        if fill_unread_from_sidecars(meta, beside, sidecars):
            cap_and_warn(meta, fmt, loggable(candidate.physical_path))
        return meta
    if names is not None:
        fill_from_sidecars(meta, beside, sidecars)
    return settled(meta, as_file, fmt, reached)
