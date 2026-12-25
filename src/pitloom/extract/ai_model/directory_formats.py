# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Model formats that are a directory: a Core ML package (``.mlpackage``),
a compiled Core ML model (``.mlmodelc``), a TensorFlow SavedModel and an
Orbax checkpoint. Pitloom has a reader for the first
(:data:`READ_DIRECTORY_FORMATS`) and only recognises the others.

:func:`recognise_directory` is a pure function of a directory's name and of
what one marker file in it holds, bounded: no weight is parsed, nothing is
opened here (the caller's *read* does it). The directory is the model; its
files are the model's package's files.

==============  ================================================
Format          Rule
==============  ================================================
Core ML         a directory named ``*.mlpackage`` whose
package         ``Manifest.json`` is a JSON object with a string
                ``fileFormatVersion``, an object
                ``itemInfoEntries`` and a string
                ``rootModelIdentifier``
Compiled        a directory named ``*.mlmodelc`` whose
Core ML         ``metadata.json`` is a JSON array whose first
                item is an object with a string
                ``metadataOutputVersion``
TensorFlow      a directory holding ``saved_model.pb`` that
SavedModel      opens ``08 01 12`` (schema version 1, then the
                first ``meta_graphs``), or ``saved_model.pbtxt``
                whose first statement is
                ``saved_model_schema_version`` or ``meta_graphs``
Orbax           a directory holding ``_CHECKPOINT_METADATA``
checkpoint      that is a JSON object with an ``item_handlers``
                key (a ``CheckpointManager`` step)
==============  ================================================

A suffix names a bundle (``.mlpackage``, ``.mlmodelc``) and decides its one
marker; any other directory is asked for the SavedModel markers, then
Orbax's. A marker is read only through *read*, which returns ``None`` for a
marker that is not there as a regular file; a marker read whole is at most
:data:`MAX_MARKER_BYTES` (over it, :class:`MarkerOverCap`: the directory is
not recognised, and the caller says so).

No fact is taken from a marker here: it only shows the format. Which marker
showed it is the claim of the model's format
(:mod:`pitloom.core.model_format_entry`): ``Location`` the marker.

See also: :mod:`pitloom.extract._model_directory` (discovery, the files of
the directory and the entry) and :mod:`pitloom.extract.ai_model.unread_formats`
(the single-file formats with no reader).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any, Final

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.internal_error import reraise_internal
from pitloom.core.model_format_recognition import BY_MARKER, FormatRecognition
from pitloom.messages.files import Cap

__all__ = [
    "CONTAINER_FORMATS",
    "DIRECTORY_FORMATS",
    "MARKER_CAP",
    "MAX_MARKER_BYTES",
    "PACKAGE_MANIFEST",
    "READ_DIRECTORY_FORMATS",
    "Marker",
    "MarkerOverCap",
    "bundle_format",
    "container_marker_names",
    "container_part",
    "is_marker_name",
    "markers_of",
    "package_manifest",
    "recognise_directory",
]

#: The formats recognised here: every one is a directory.
DIRECTORY_FORMATS: Final = frozenset(
    {
        AiModelFormat.COREML_COMPILED,
        AiModelFormat.COREML_PACKAGE,
        AiModelFormat.ORBAX,
        AiModelFormat.TF_SAVEDMODEL,
    }
)

#: Those with a reader, which takes the directory on disk
#: (:mod:`pitloom.extract.ai_model.coreml_package`).
READ_DIRECTORY_FORMATS: Final = frozenset({AiModelFormat.COREML_PACKAGE})

#: The formats a directory is recognised as by a marker file in it, whatever
#: its name (a SavedModel, an Orbax checkpoint): unlike a bundle's suffix, the
#: marker alone does not make an ordinary directory (a Python package, a
#: folder beside a model file Pitloom reads) a model
#: (:mod:`pitloom.extract._model_directory`).
CONTAINER_FORMATS: Final = frozenset({AiModelFormat.ORBAX, AiModelFormat.TF_SAVEDMODEL})

#: Most bytes of a marker read whole (a JSON file): real ones hold 262 bytes
#: (Orbax) to 6 KiB (a compiled Core ML model's ``metadata.json``).
MAX_MARKER_BYTES: Final = 256 * 1024
#: The cap a marker over :data:`MAX_MARKER_BYTES` is said over.
MARKER_CAP: Final = Cap(MAX_MARKER_BYTES, "byte", "model-directory-marker")
#: Leading bytes of a marker checked by its opening only (``saved_model.pb``
#: is the whole graph: megabytes).
_PREFIX_BYTES: Final = 4096

#: The marker of a Core ML package, which names its model file.
PACKAGE_MANIFEST: Final = "Manifest.json"
_COMPILED_METADATA: Final = "metadata.json"
_SAVED_MODEL_PB: Final = "saved_model.pb"
_SAVED_MODEL_PBTXT: Final = "saved_model.pbtxt"
_ORBAX_METADATA: Final = "_CHECKPOINT_METADATA"

#: A bundle's suffix (lowercase) to its format.
_BUNDLES: Final = {
    ".mlmodelc": AiModelFormat.COREML_COMPILED,
    ".mlpackage": AiModelFormat.COREML_PACKAGE,
}


@dataclass(frozen=True)
class Marker:
    """A file in a directory that shows its format.

    Attributes:
        name: Its name in the directory, spelt exactly.
        whole: Whether it is read whole (up to :data:`MAX_MARKER_BYTES`), not
            only its opening.
    """

    name: str
    whole: bool

    @property
    def limit(self) -> int:
        """Most bytes *read* returns of it: one over the cap for a whole
        read, so an over-cap file shows."""
        return MAX_MARKER_BYTES + 1 if self.whole else _PREFIX_BYTES


_BUNDLE_MARKERS: Final = {
    AiModelFormat.COREML_COMPILED: Marker(_COMPILED_METADATA, True),
    AiModelFormat.COREML_PACKAGE: Marker(PACKAGE_MANIFEST, True),
}
#: What a directory with no bundle suffix is asked, in this order.
_CONTAINER_MARKERS: Final = (
    (Marker(_SAVED_MODEL_PB, False), AiModelFormat.TF_SAVEDMODEL),
    (Marker(_SAVED_MODEL_PBTXT, False), AiModelFormat.TF_SAVEDMODEL),
    (Marker(_ORBAX_METADATA, True), AiModelFormat.ORBAX),
)
_CONTAINER_NAMES: Final = frozenset(m.name for m, _ in _CONTAINER_MARKERS)


class MarkerOverCap(Exception):
    """A marker read whole is larger than :data:`MAX_MARKER_BYTES`: the
    directory is not recognised by it.

    Attributes:
        marker: The marker.
    """

    def __init__(self, marker: Marker) -> None:
        super().__init__(marker.name)
        self.marker = marker


def bundle_format(name: str) -> AiModelFormat | None:
    """The format a directory named *name* is a bundle of, by its suffix
    (in any letter case); ``None`` for any other name."""
    return _BUNDLES.get(PurePosixPath(name).suffix.lower())


def marker_format(directory: str, marker: str) -> AiModelFormat:
    """The format the file *marker* marks in a directory named *directory*:
    its bundle suffix's, else the container's of that marker;
    :attr:`~pitloom.core.ai_metadata.AiModelFormat.UNKNOWN` for neither."""
    containers = {found.name: fmt for found, fmt in _CONTAINER_MARKERS}
    return bundle_format(directory) or containers.get(marker, AiModelFormat.UNKNOWN)


def is_marker_name(name: str) -> bool:
    """Whether a file named *name* would show its directory is a container
    format (a SavedModel or an Orbax checkpoint), spelt exactly."""
    return name in _CONTAINER_NAMES


def container_marker_names() -> frozenset[str]:
    """The names of the files that mark a container format (a SavedModel, an
    Orbax checkpoint) in a directory, spelt exactly."""
    return _CONTAINER_NAMES


#: The files directly in a SavedModel directory that are its own, beside
#: its marker (TensorFlow's layout: ``fingerprint.pb``, ``keras_metadata.pb``
#: of a Keras export), and its directories.
_SAVED_MODEL_FILES: Final = frozenset(
    {_SAVED_MODEL_PB, _SAVED_MODEL_PBTXT, "fingerprint.pb", "keras_metadata.pb"}
)
_SAVED_MODEL_DIRS: Final = frozenset({"variables", "assets", "assets.extra"})
#: The same for an Orbax checkpoint step (the layout measured): its files,
#: its directories, and each item directory, which holds a ``_METADATA``.
_ORBAX_FILES: Final = frozenset(
    {_ORBAX_METADATA, "_METADATA", "manifest.ocdbt", "commit_success.txt"}
)
_ORBAX_DIRS: Final = frozenset({"d"})
_ORBAX_PROCESS_DIR: Final = re.compile(r"ocdbt\.process_[0-9]+")
_ORBAX_ITEM_MARKER: Final = "_METADATA"


def container_part(fmt: AiModelFormat, rel: str, listed: Callable[[str], bool]) -> bool:
    """Whether the file *rel* (its POSIX path from the directory) is part of
    the container format *fmt* (one of :data:`CONTAINER_FORMATS`) whose
    marker is in that directory, by a fixed list of names: a SavedModel's
    marker, ``fingerprint.pb``, ``keras_metadata.pb`` and every file under
    ``variables/``, ``assets/`` and ``assets.extra/``; an Orbax step's
    ``_CHECKPOINT_METADATA``, ``_METADATA``, ``manifest.ocdbt``,
    ``commit_success.txt`` and every file under ``d/``, an
    ``ocdbt.process_<n>/`` or an item directory (one *listed* says holds a
    ``_METADATA``: *listed* is asked a POSIX path from the directory). Any
    other file in the directory (a ``README.md``, an ``__init__.py``, another
    model file) is not."""
    top, _, below = rel.partition("/")
    if fmt == AiModelFormat.TF_SAVEDMODEL:
        return top in _SAVED_MODEL_DIRS if below else top in _SAVED_MODEL_FILES
    if fmt != AiModelFormat.ORBAX:
        return False
    if not below:
        return top in _ORBAX_FILES
    return (
        top in _ORBAX_DIRS
        or _ORBAX_PROCESS_DIR.fullmatch(top) is not None
        or listed(f"{top}/{_ORBAX_ITEM_MARKER}")
    )


def markers_of(name: str) -> tuple[tuple[Marker, AiModelFormat], ...]:
    """The markers a directory named *name* is asked, each with the format
    it shows: a bundle's one, else the container formats', in order."""
    fmt = bundle_format(name)
    if fmt is not None:
        return ((_BUNDLE_MARKERS[fmt], fmt),)
    return _CONTAINER_MARKERS


def _json_of(data: bytes) -> Any:
    """*data* parsed as JSON (a UTF-8 BOM allowed), else ``None``."""
    try:
        return json.loads(data)
    except (ValueError, RecursionError) as exc:  # UnicodeDecodeError: ValueError
        reraise_internal(exc)
        return None


def package_manifest(data: bytes) -> dict[str, Any] | None:
    """The ``Manifest.json`` of a Core ML package, when *data* is one; else
    ``None``."""
    found = _json_of(data)
    whole = (
        isinstance(found, dict)
        and isinstance(found.get("fileFormatVersion"), str)
        and isinstance(found.get("itemInfoEntries"), dict)
        and isinstance(found.get("rootModelIdentifier"), str)
    )
    return found if whole else None


def _compiled_metadata(data: bytes) -> dict[str, Any] | None:
    """The first item of a compiled Core ML model's ``metadata.json``, when
    *data* is one; else ``None``."""
    found = _json_of(data)
    if not isinstance(found, list) or not found or not isinstance(found[0], dict):
        return None
    first: dict[str, Any] = found[0]
    return first if isinstance(first.get("metadataOutputVersion"), str) else None


def _is_orbax_metadata(data: bytes) -> bool:
    """Whether *data* is an Orbax ``_CHECKPOINT_METADATA``."""
    found = _json_of(data)
    return isinstance(found, dict) and "item_handlers" in found


#: ``saved_model.pb``: field 1 (``saved_model_schema_version``) varint 1,
#: then field 2 (``meta_graphs``), length-delimited.
_SAVED_MODEL_OPENING: Final = b"\x08\x01\x12"
#: ``saved_model.pbtxt``: white space and ``#`` comments, then the first
#: field of a ``SavedModel``.
_PBTXT_OPENING: Final = re.compile(
    rb"(?:\s|#[^\n]*\n)*(?:saved_model_schema_version|meta_graphs)\b"
)


def _is_saved_model(marker: Marker, data: bytes) -> bool:
    """Whether *data*, the opening of *marker*, is a SavedModel's."""
    if marker.name == _SAVED_MODEL_PB:
        return data.startswith(_SAVED_MODEL_OPENING)
    return _PBTXT_OPENING.match(data) is not None


def _shows(marker: Marker, fmt: AiModelFormat, data: bytes) -> bool:
    """Whether *data*, read of *marker*, shows *fmt*."""
    if fmt == AiModelFormat.COREML_PACKAGE:
        return package_manifest(data) is not None
    if fmt == AiModelFormat.COREML_COMPILED:
        return _compiled_metadata(data) is not None
    if fmt == AiModelFormat.ORBAX:
        return _is_orbax_metadata(data)
    return _is_saved_model(marker, data)


def recognise_directory(
    name: str, read: Callable[[Marker], bytes | None]
) -> FormatRecognition | None:
    """The format of the directory named *name* (a bare name or a POSIX
    path), when one of its markers (:func:`markers_of`) shows one of
    :data:`DIRECTORY_FORMATS`, with the marker that showed it; ``None``
    otherwise (the module docstring has each rule). *read* returns at most
    :attr:`Marker.limit` bytes of a marker, or ``None`` when it is not
    there as a regular file.

    Raises:
        MarkerOverCap: A marker read whole is over :data:`MAX_MARKER_BYTES`;
            no later marker is asked.
    """
    for marker, fmt in markers_of(PurePosixPath(name).name):
        data = read(marker)
        if data is None:
            continue
        if marker.whole and len(data) > MAX_MARKER_BYTES:
            raise MarkerOverCap(marker)
        if _shows(marker, fmt, data):
            return FormatRecognition(fmt, BY_MARKER, marker=marker.name)
    return None
