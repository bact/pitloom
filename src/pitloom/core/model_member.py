# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A file that is part of a model but is not its model file: the weights
file of an OpenVINO IR pair, whose model file is the ``.xml`` that names the
graph; or another serialisation of the model in a format Pitloom has no
reader for (a ``flax_model.msgpack`` beside the ``model.safetensors`` whose
facts were read), with its own weights file for an OpenVINO IR; or a file in
the directory that is the model (a Core ML ``.mlpackage``), or in a
directory that is another serialisation of it; or a Hugging Face file
beside the model that states facts of it or is of its tokenizer
(``config.json``, ``tokenizer.json``), listed under the model with the
files it consists of.

The record is what Pitloom measured: the file's name (beside the model
file; for a file in a directory, its POSIX path from the directory's
parent, ``x.mlpackage/Manifest.json``; never an absolute path), its digests
as lowercase hex and its size in bytes (``None``: not measured, the file is
still there; no digest is not no file; why not, when known) and, for a
serialisation, what its format is (:class:`Serialisation`). Assembly decides
how a format says it (:mod:`pitloom.assemble.spdx3._ai_member_files`).

A file the model consists of is inside it: a claim made from one names
the model as its source (``artifact-content``). A file of the role
:data:`COMPANION_ROLE` is beside the model, no part of it: a claim made
from one names that file as its source (``companion-file``; by its place,
``repository`` in a checkout Pitloom fetched).

See also: :attr:`pitloom.core.ai_metadata.AiModelMetadata.member_files`
and :mod:`pitloom.extract._model_grouping` (the grouping rule).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from pitloom.core.untrusted_text import FILE_SYSTEM_PATH

__all__ = [
    "COMPANION_ROLE",
    "DIRECTORY_ROLE",
    "LINK_OUT_OF_FOLDER",
    "SERIALISATION_ROLE",
    "WEIGHTS_ROLE",
    "MemberFile",
    "Serialisation",
]

#: The role of the weights file of the model's own OpenVINO IR pair.
WEIGHTS_ROLE: Final = "weights"
#: The role of a file of another serialisation of the model.
SERIALISATION_ROLE: Final = "serialisation"
#: The role of a file in the directory that is the model.
DIRECTORY_ROLE: Final = "directory"
#: The role of a Hugging Face file beside the model that states facts of it
#: or is of its tokenizer (``config.json``, ``tokenizer.json``).
COMPANION_ROLE: Final = "companion"

#: Why a file of a model is not measured when it is a link (symbolic, or a
#: junction) out of the model's folder
#: (``pitloom.extract._beside.link_leaves``): the one unmeasured reason
#: assembly asks of (a project's own file element of the path records what
#: its build ships, no file of the model).
LINK_OUT_OF_FOLDER: Final = "link out of the model's directory, not followed"


@dataclass(frozen=True)
class Serialisation:
    """What a member file is another serialisation of the model in.

    Attributes:
        model_format: Its format's name (an
            :class:`~pitloom.core.ai_metadata.AiModelFormat` value), never
            read: Pitloom has no reader for it.
        part_of: For the weights file of an OpenVINO IR pair, the name of
            the pair's model file (the ``.xml``); ``None`` for a model file.
        directory: For a file in a directory that is the serialisation (a
            Core ML ``.mlpackage``), the directory's name; ``None`` for a
            file that is one.
    """

    model_format: str
    part_of: str | None = None
    directory: str | None = None


@dataclass(frozen=True)
class MemberFile:
    """A file that is part of a model and is not its model file.

    Attributes:
        name: Its file name, in the model file's directory; for a file in a
            directory, its POSIX path from that directory's parent.
        role: What it is to the model, in words (:data:`WEIGHTS_ROLE`,
            :data:`SERIALISATION_ROLE`, :data:`DIRECTORY_ROLE`,
            :data:`COMPANION_ROLE`).
        sha256: Its SHA-256, lowercase hex; ``None`` when not measured.
        sha512: Its SHA-512, lowercase hex; ``None`` when not measured.
        size: Its size in bytes; ``None`` when not measured. No SPDX 3.0.1
            property holds it.
        serialisation: For :data:`SERIALISATION_ROLE`, what it is a
            serialisation in; ``None`` otherwise.
        unmeasured: Why its digests are ``None`` when that is known and not
            a missing file (``dangling symbolic link``); ``None`` otherwise.
        lfs_oid: For a Git LFS pointer, the SHA-256 it states of the content
            it stands for, never a measured digest: only an ID registry
            lookup reads it, as a project file's
            (:meth:`~pitloom.core.project.ProjectFile.registry_sha256`);
            ``None`` otherwise.
    """

    name: str = field(metadata={FILE_SYSTEM_PATH: True})
    role: str
    sha256: str | None = None
    sha512: str | None = None
    size: int | None = None
    serialisation: Serialisation | None = None
    unmeasured: str | None = None
    lfs_oid: str | None = None
