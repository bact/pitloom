# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Model formats that are a directory, which Pitloom recognises but does not
read: a Core ML package (``.mlpackage``), a compiled Core ML model
(``.mlmodelc``), a TensorFlow SavedModel and an Orbax checkpoint.

:func:`recognise_directory` is a pure function of a directory's name and of
what one marker file in it holds, bounded: no weight is parsed, nothing is
opened here (the caller's *read* does it). The directory is the model; its
files are the model's package's files.

==============  ================================================  =========
Format          Rule                                              Evidence
==============  ================================================  =========
Core ML         a directory named ``*.mlpackage`` whose           measured
package         ``Manifest.json`` is a JSON object with a string
                ``fileFormatVersion``, an object
                ``itemInfoEntries`` and a string
                ``rootModelIdentifier``
Compiled        a directory named ``*.mlmodelc`` whose            measured
Core ML         ``metadata.json`` is a JSON array whose first
                item is an object with a string
                ``metadataOutputVersion``
TensorFlow      a directory holding ``saved_model.pb`` that       declared
SavedModel      opens ``08 01 12`` (schema version 1, then the    (by name)
                first ``meta_graphs``), or ``saved_model.pbtxt``
                whose first statement is
                ``saved_model_schema_version`` or ``meta_graphs``
Orbax           a directory holding ``_CHECKPOINT_METADATA``      measured
checkpoint      that is a JSON object with an ``item_handlers``
                key (a ``CheckpointManager`` step)
==============  ================================================  =========

A suffix names a bundle (``.mlpackage``, ``.mlmodelc``) and decides its one
marker; any other directory is asked for the SavedModel markers, then
Orbax's. A marker is read only through *read*, which returns ``None`` for a
marker that is not there as a regular file; a marker read whole is at most
:data:`MAX_MARKER_BYTES` (over it, :class:`MarkerOverCap`: the directory is
not recognised, and the caller says so).

A compiled Core ML model's ``metadata.json`` also states a few facts safe to
record as declared (:func:`compiled_metadata_facts`): its Core ML
specification version and the ``coremltools`` version that wrote it. Its
``author``, ``license``, ``version`` and ``shortDescription`` are free text
that real files fill with pointers to a model card (``Please refer to the
Model Card ...``) or a Hub id, so they are not taken.

See also: :mod:`pitloom.extract._model_directory` (discovery, the files of
the directory and the entry) and :mod:`pitloom.extract.ai_model.sidecar_only`
(the single-file formats recognised, not read).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Final

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.evidence import DECLARED, evidence_segment
from pitloom.core.internal_error import reraise_internal
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.extract.ai_model._stated_text import stated_text
from pitloom.extract.ai_model.sidecar_only import Recognition, format_only_entry
from pitloom.messages.files import Cap

__all__ = [
    "CONTAINER_FORMATS",
    "DIRECTORY_FORMATS",
    "MARKER_CAP",
    "MAX_MARKER_BYTES",
    "Marker",
    "MarkerOverCap",
    "bundle_format",
    "compiled_metadata_facts",
    "container_marker_names",
    "container_part",
    "directory_entry",
    "directory_recognition_of",
    "directory_reader_for",
    "is_marker_name",
    "markers_of",
    "recognise_directory",
]

#: The formats recognised here: every one is a directory, with no reader.
DIRECTORY_FORMATS: Final = frozenset(
    {
        AiModelFormat.COREML_COMPILED,
        AiModelFormat.COREML_PACKAGE,
        AiModelFormat.ORBAX,
        AiModelFormat.TF_SAVEDMODEL,
    }
)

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

_MANIFEST: Final = "Manifest.json"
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
    AiModelFormat.COREML_PACKAGE: Marker(_MANIFEST, True),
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


def _is_manifest(data: bytes) -> bool:
    """Whether *data* is a Core ML package's ``Manifest.json``."""
    found = _json_of(data)
    return (
        isinstance(found, dict)
        and isinstance(found.get("fileFormatVersion"), str)
        and isinstance(found.get("itemInfoEntries"), dict)
        and isinstance(found.get("rootModelIdentifier"), str)
    )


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
        return _is_manifest(data)
    if fmt == AiModelFormat.COREML_COMPILED:
        return _compiled_metadata(data) is not None
    if fmt == AiModelFormat.ORBAX:
        return _is_orbax_metadata(data)
    return _is_saved_model(marker, data)


def recognise_directory(
    name: str, read: Callable[[Marker], bytes | None]
) -> AiModelFormat | None:
    """The format of the directory named *name* (a bare name or a POSIX
    path), when one of its markers (:func:`markers_of`) shows one of
    :data:`DIRECTORY_FORMATS`; ``None`` otherwise (the module docstring has
    each rule). *read* returns at most :attr:`Marker.limit` bytes of a
    marker, or ``None`` when it is not there as a regular file.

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
            return fmt
    return None


_BASIS: Final = {
    AiModelFormat.COREML_PACKAGE: Recognition(
        "Manifest.json with fileFormatVersion, itemInfoEntries and rootModelIdentifier",
        "marker_file",
        False,
    ),
    AiModelFormat.COREML_COMPILED: Recognition(
        "metadata.json with metadataOutputVersion", "marker_file", False
    ),
    AiModelFormat.ORBAX: Recognition(
        "_CHECKPOINT_METADATA with item_handlers", "marker_file", False
    ),
    AiModelFormat.TF_SAVEDMODEL: Recognition(
        "saved_model.pb or saved_model.pbtxt and its first field",
        "marker_file_name_and_leading_bytes",
        True,
    ),
}


def directory_recognition_of(fmt: AiModelFormat) -> Recognition:
    """How a directory of *fmt* (one of :data:`DIRECTORY_FORMATS`) is
    recognised: the one record its entry's ``format`` provenance and its
    record as another serialisation of a model both say."""
    return _BASIS[fmt]


#: ``userDefinedMetadata`` keys of a compiled Core ML model naming the tool
#: that wrote it.
_COREMLTOOLS_VERSION: Final = "com.github.apple.coremltools.version"


def compiled_metadata_facts(data: bytes) -> list[tuple[str, str, str]]:
    """The facts a compiled Core ML model's ``metadata.json`` (*data*, read
    whole) states that are recorded, as ``(field, value, key)``: the Core ML
    specification version (``format_version``) and the ``coremltools``
    version that wrote it (``writing_tool``, ``writing_tool_version``). None
    for a file that is no such metadata, or a value of another type."""
    first = _compiled_metadata(data)
    if first is None:
        return []
    facts: list[tuple[str, str, str]] = []
    spec = first.get("specificationVersion")
    if isinstance(spec, int) and not isinstance(spec, bool) and spec >= 0:
        facts.append(("format_version", str(spec), "specificationVersion"))
    user = first.get("userDefinedMetadata")
    version = (
        stated_text(user.get(_COREMLTOOLS_VERSION)) if isinstance(user, dict) else None
    )
    if version is not None:
        key = f"userDefinedMetadata.{_COREMLTOOLS_VERSION}"
        facts.append(("writing_tool", "coremltools", key))
        facts.append(("writing_tool_version", version, key))
    return facts


def directory_entry(
    fmt: AiModelFormat, dir_name: str, metadata: bytes | None = None
) -> AiModelMetadata:
    """The entry of the directory *dir_name* of *fmt* (one of
    :data:`DIRECTORY_FORMATS`): :func:`~pitloom.extract.ai_model.
    sidecar_only.format_only_entry` by its recognition, and, for a compiled
    Core ML model, the facts of its ``metadata.json`` (*metadata*) as
    declared (:func:`compiled_metadata_facts`)."""
    meta = format_only_entry(fmt, dir_name, directory_recognition_of(fmt))
    if fmt != AiModelFormat.COREML_COMPILED or metadata is None:
        return meta
    source = provenance_source(f"{dir_name}/{_COMPILED_METADATA}")
    for field_name, value, key in compiled_metadata_facts(metadata):
        setattr(meta.format_info, field_name, value)
        entry = provenance_segment(source, "Field", key)
        meta.provenance[field_name] = f"{entry} | {evidence_segment(DECLARED)}"
    return meta


def directory_reader_for(fmt: AiModelFormat) -> Callable[[Path], AiModelMetadata]:
    """The reader :data:`~pitloom.extract.ai_model.reader.REGISTRY` lists for
    *fmt*: :func:`directory_entry` of the directory's name; it opens
    nothing."""

    def read(path: Path) -> AiModelMetadata:
        return directory_entry(fmt, path.name)

    return read
