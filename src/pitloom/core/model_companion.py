# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A file that belongs to a model but is not its model file: the weights
file of an OpenVINO IR pair, whose model file is the ``.xml`` that names the
graph; or another serialisation of the model in a format Pitloom recognises
but does not read (a ``flax_model.msgpack`` beside the ``model.safetensors``
whose facts were read), with its own weights file for an OpenVINO IR, or that
a run listing one model does not read (a ``model.tflite`` there); or a
file in the directory that is the model (a Core ML ``.mlpackage``), or in a
directory that is another serialisation of it.

The record is what Pitloom measured: the file's name (beside the model
file; for a file in a directory, its POSIX path from the directory's
parent, ``x.mlpackage/Manifest.json``; never an absolute path), its digests
as lowercase hex and its size in bytes (``None``: not measured, the file is
still there; no digest is not no file; why not, when known) and, for a
serialisation, what its format is, how that was recognised and why the file
is the model's
(:class:`Serialisation`). Assembly decides how a format says it
(:mod:`pitloom.assemble.spdx3._ai_contained_files`).

See also: :attr:`pitloom.core.ai_metadata.AiModelMetadata.companion_files`
and :mod:`pitloom.extract._model_grouping` (the grouping rule).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

__all__ = [
    "DIRECTORY_ROLE",
    "GROUPED_BY",
    "SERIALISATION_ROLE",
    "WEIGHTS_ROLE",
    "CompanionFile",
    "Serialisation",
]

#: The role of the weights file of the model's own OpenVINO IR pair.
WEIGHTS_ROLE: Final = "weights"
#: The role of a file of another serialisation of the model.
SERIALISATION_ROLE: Final = "serialisation"
#: The role of a file in the directory that is the model.
DIRECTORY_ROLE: Final = "directory"
#: Why a file is a serialisation of the model, the one rule
#: (:func:`pitloom.extract._model_grouping.group_serialisations`).
GROUPED_BY: Final = "same directory as the model file, which holds a config.json"


@dataclass(frozen=True)
class Serialisation:
    """Why a companion file is another serialisation of the model.

    Attributes:
        model_format: Its format's name (an
            :class:`~pitloom.core.ai_metadata.AiModelFormat` value), never
            read: no reader for it, or none needed, or (*readable*) not in
            this run.
        evidence: How sure the format is: ``measured_read`` (by its bytes)
            or ``declared`` (by its name), the levels of
            :mod:`pitloom.core.evidence`.
        basis: What the format was recognised by (``TFL3 at byte offset
            4``), as its model file's entry would say it.
        part_of: For the weights file of an OpenVINO IR pair, the name of
            the pair's model file (the ``.xml``); ``None`` for a model file.
        grouped_by: Why it is the model's: :data:`GROUPED_BY`.
        directory: For a file in a directory that is the serialisation (a
            Core ML ``.mlpackage``), the directory's name; ``None`` for a
            file that is one.
        readable: Whether Pitloom has a reader for its format: a run that
            lists one model (``loom model``) lists it under that model
            without reading it, and naming the file on its own reads it.
    """

    model_format: str
    evidence: str
    basis: str
    part_of: str | None = None
    grouped_by: str = GROUPED_BY
    directory: str | None = None
    readable: bool = False


@dataclass(frozen=True)
class CompanionFile:
    """A file beside a model file that belongs to the same model.

    Attributes:
        name: Its file name, in the model file's directory; for a file in a
            directory, its POSIX path from that directory's parent.
        role: What it is to the model, in words (:data:`WEIGHTS_ROLE`,
            :data:`SERIALISATION_ROLE`, :data:`DIRECTORY_ROLE`).
        sha256: Its SHA-256, lowercase hex; ``None`` when not measured.
        sha512: Its SHA-512, lowercase hex; ``None`` when not measured.
        size: Its size in bytes; ``None`` when not measured. No SPDX 3.0.1
            property holds it (format gap FG-9).
        serialisation: For :data:`SERIALISATION_ROLE`, what it is a
            serialisation in and why; ``None`` otherwise.
        unmeasured: Why its digests are ``None`` when that is known and not
            a missing file (``dangling symbolic link``); ``None`` otherwise.
    """

    name: str
    role: str
    sha256: str | None = None
    sha512: str | None = None
    size: int | None = None
    serialisation: Serialisation | None = None
    unmeasured: str | None = None
