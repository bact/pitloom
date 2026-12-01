# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Model formats Pitloom recognises by their bytes or names before any
reader runs (the sidecar-only tier): TensorFlow Lite and Core ML
``.mlmodel`` (read since by their own readers,
:mod:`pitloom.extract.ai_model.tflite` and
:mod:`pitloom.extract.ai_model.coreml`), Flax, OpenVINO IR and
``rust_model.ot`` (not read).

:func:`recognise` is a pure function of a file's leading bytes and its name:
no weight is parsed, nothing is opened. Each format has a first check that is
cheap (a magic, a name, an extension) and a second that the leading bytes
must pass; a file that fails the second is not this format and is treated as
it was before this module existed (it is not a model, quietly):

=============  ==============================================  ============
Format         Rule                                            Evidence
=============  ==============================================  ============
TensorFlow     bytes ``TFL3`` at offset 4                      measured
Lite
Flax           file name ``flax_model.msgpack`` and a first    declared
               byte that opens a MessagePack map               (by name)
Core ML        extension ``.mlmodel`` and the bytes ``0x08``,  declared
               a byte under ``0x80``, ``0x12``                 (by name)
OpenVINO IR    extension ``.xml`` whose root element is        measured
               ``net`` with a whole-number ``version``, then
               a ``layers`` element (a bounded text scan,
               never an XML parser), and a same-stem ``.bin``
               beside it
``rust_model``  file name ``rust_model.ot`` and the ZIP        declared
               signature ``PK\\x03\\x04``                      (by name)
=============  ==============================================  ============

*Declared by name* means the entry says the format was named, not proved: a
ZIP that is called ``rust_model.ot`` is not shown to hold ``tch`` tensors.

The OpenVINO IR is two files. The ``.xml`` is the model file (the entry's
name, hashes and path): it is the file whose content says what the format
is, and a project lists it as the model. The ``.bin`` holds the weights and
is a :class:`~pitloom.core.model_companion.CompanionFile` of the entry,
digested, which the model package ``contains``.

See also: :mod:`pitloom.extract.ai_model.reader` (detection and dispatch),
:mod:`pitloom.extract.ai_model.format_roles` (what each ruling decides for
these formats) and :func:`pitloom.extract.scanner.read_model_candidate` (the
entry's sidecars and its one ``reader-missing`` line).
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.evidence import (
    DECLARED,
    NO_READER,
    Fact,
    evidence_segment,
    record_fact,
)
from pitloom.core.provenance import provenance_segment, provenance_source

__all__ = [
    "CANDIDATE_NAMES",
    "CANDIDATE_SUFFIXES",
    "NEEDS_PAIR",
    "PAIR_SUFFIX",
    "PREFIX_BYTES",
    "SIDECAR_ONLY_FORMATS",
    "WEIGHT_FIELDS",
    "Recognition",
    "beside",
    "could_be_unread_model",
    "format_only_entry",
    "pair_name",
    "reader_for",
    "recognise",
    "recognition_of",
]

#: Leading bytes every recogniser looks at, at most: the OpenVINO ``.xml``
#: prologue (declaration, comments) before its ``net`` root is the longest.
PREFIX_BYTES: Final = 4096

#: The formats :func:`recognise` can name: a record of them, which no code
#: consults (the recognisers decide what is recognised; taking a format out
#: of this set changes nothing). Whether a format is read, grouped, listed
#: under a model directory, lets a container stand or is built late is each
#: ruling's own literal set in :mod:`pitloom.extract.ai_model.format_roles`,
#: none derived from this one; a test holds them in step.
SIDECAR_ONLY_FORMATS: Final = frozenset(
    {
        AiModelFormat.COREML,
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
        AiModelFormat.TFLITE,
    }
)

#: The suffixes a scan (a project, a wheel, a folder target) sniffs for these
#: formats, beyond :func:`~pitloom.core.ai_metadata.model_file_suffixes`: a
#: format whose rule names the suffix (an OpenVINO IR ``.xml`` only beside
#: its ``.bin``: :func:`could_be_unread_model`). A suffix only decides what is
#: looked at, never what a file is. A folder that holds one model in several
#: serialisations (Safetensors beside Flax and ``rust_model.ot``, a Hugging
#: Face ``config.json``) still has one model:
#: :mod:`pitloom.extract._model_grouping`.
CANDIDATE_SUFFIXES: Final = frozenset({".mlmodel", ".tflite", ".xml"})
#: The file names a scan sniffs for the formats recognised by their exact
#: name.
CANDIDATE_NAMES: Final = frozenset({"flax_model.msgpack", "rust_model.ot"})

#: Formats whose model file needs a file beside it to be the format
#: (:func:`pair_name`).
NEEDS_PAIR: Final = frozenset({AiModelFormat.OPENVINO})
#: The suffix of the weights file beside an OpenVINO IR ``.xml``.
PAIR_SUFFIX: Final = ".bin"

#: What a model needs its weights for, as the provenance names the fields:
#: the parameter count, the tensor data types (a model's quantisation) and
#: the format's own metadata.
WEIGHT_FIELDS: Final = ("parameter_count", "quantization", "raw_metadata")

_FLAX_NAME: Final = "flax_model.msgpack"
_RUST_OT_NAME: Final = "rust_model.ot"
_ZIP_LOCAL_HEADER: Final = b"PK\x03\x04"
_TFLITE_MAGIC: Final = b"TFL3"
_TFLITE_OFFSET: Final = 4
#: First bytes that open a MessagePack map: fixmap ``0x80``-``0x8f``,
#: ``map 16`` and ``map 32``.
_MAP_OPENERS: Final = frozenset({*range(0x80, 0x90), 0xDE, 0xDF})
_COREML_SUFFIX: Final = ".mlmodel"
#: Core ML ``Model`` protobuf: field 1 (``specificationVersion``) as a
#: varint, then field 2 (``description``) as length-delimited.
_COREML_FIELD_1: Final = 0x08
_COREML_FIELD_2: Final = 0x12
_VARINT_ONE_BYTE: Final = 0x80

_BOM: Final = b"\xef\xbb\xbf"
_SPACE: Final = re.compile(rb"[ \t\r\n]*")
#: The ``net`` root's start tag (no ``>`` in an attribute value: the IR
#: writes none) with a ``version`` attribute that is a whole number, IR v10
#: and v11 as measured (``<net name="Model0" version="11">``).
_NET_ROOT: Final = re.compile(
    rb"<net(?=[\s/>])[^>]*?\sversion\s*=\s*(?:\"[0-9]+\"|'[0-9]+')[^>]*>"
)
#: The ``layers`` element the IR opens right after its root.
_LAYERS: Final = re.compile(rb"<layers(?=[\s/>])")
#: What may come before the root element, as (opener, closer).
_PROLOG: Final = ((b"<?", b"?>"), (b"<!--", b"-->"), (b"<!DOCTYPE", b">"))


def _opens_net(prefix: bytes) -> bool:
    """Whether the XML text *prefix* opens an OpenVINO IR: after its
    declaration, comments and a ``DOCTYPE`` without an internal subset, the
    first tag is ``<net`` with a ``version`` attribute that is a whole
    number, and a ``<layers`` element opens after it within *prefix*. A
    text scan; no XML parser runs on a file that is untrusted. A prologue
    or a root tag the prefix ends in is no match."""
    data = prefix[len(_BOM) :] if prefix.startswith(_BOM) else prefix
    pos = 0
    while True:
        space = _SPACE.match(data, pos)
        pos = pos if space is None else space.end()
        for opener, closer in _PROLOG:
            if data.startswith(opener, pos):
                end = data.find(closer, pos + len(opener))
                if end < 0:
                    return False
                pos = end + len(closer)
                break
        else:
            root = _NET_ROOT.match(data, pos)
            return root is not None and _LAYERS.search(data, root.end()) is not None


def could_be_unread_model(name: str, listed: Callable[[str], bool]) -> bool:
    """Whether the file *name* (a bare name) could be one of
    :data:`SIDECAR_ONLY_FORMATS` by its name alone: a name of
    :data:`CANDIDATE_NAMES`, a suffix of :data:`CANDIDATE_SUFFIXES`, and for
    an ``.xml`` its same-stem ``.bin`` *listed* beside it (asked a bare
    name). Nothing is read: a name that passes is only worth sniffing."""
    if name in CANDIDATE_NAMES:
        return True
    suffix = PurePosixPath(name).suffix.lower()
    if suffix == ".xml":
        return listed(pair_name(name))
    return suffix in CANDIDATE_SUFFIXES


def pair_name(name: str) -> str:
    """The file name of the weights beside the OpenVINO IR ``.xml`` *name*:
    its stem and ``.bin``."""
    return PurePosixPath(name).stem + PAIR_SUFFIX


def beside(model_path: Path) -> Callable[[str], bool]:
    """A test, for the file *model_path*, of whether a regular file of a given
    name is in its directory, spelt exactly so (a case-insensitive file system
    does not find ``X.BIN`` for ``x.bin``, so every system answers alike)."""

    def exists(name: str) -> bool:
        try:
            with os.scandir(model_path.parent) as entries:
                listed = any(entry.name == name for entry in entries)
            return listed and os.path.isfile(model_path.parent / name)
        except OSError:
            return False

    return exists


def recognise(prefix: bytes, name: str) -> AiModelFormat | None:
    """The format of the file named *name* (a file name or POSIX path) that
    opens with *prefix* (at most :data:`PREFIX_BYTES` bytes), if it is one of
    :data:`SIDECAR_ONLY_FORMATS`; ``None`` otherwise (the module docstring has
    each rule). A pure function: no file is opened.

    An OpenVINO IR is returned for an ``.xml`` whose root is ``net``; the
    caller checks the ``.bin`` beside it (:data:`NEEDS_PAIR`,
    :func:`pair_name`), which a name and bytes cannot show."""
    path = PurePosixPath(name)
    if prefix[_TFLITE_OFFSET : _TFLITE_OFFSET + 4] == _TFLITE_MAGIC:
        return AiModelFormat.TFLITE
    if path.name == _FLAX_NAME and prefix[:1] and prefix[0] in _MAP_OPENERS:
        return AiModelFormat.FLAX
    if path.name == _RUST_OT_NAME and prefix[:4] == _ZIP_LOCAL_HEADER:
        return AiModelFormat.RUST_OT
    suffix = path.suffix.lower()
    if (
        suffix == _COREML_SUFFIX
        and len(prefix) >= 3
        and prefix[0] == _COREML_FIELD_1
        and prefix[1] < _VARINT_ONE_BYTE
        and prefix[2] == _COREML_FIELD_2
    ):
        return AiModelFormat.COREML
    if suffix == ".xml" and _opens_net(prefix):
        return AiModelFormat.OPENVINO
    return None


@dataclass(frozen=True)
class Recognition:
    """What a format was recognised by: the provenance of its ``format``.

    Attributes:
        field: What was looked at (``TFL3 at byte offset 4``).
        method: How (``magic_bytes``, ``file_name_and_leading_bytes``).
        declared: Whether by its name (``declared``), not by its bytes
            (``measured``).
    """

    field: str
    method: str
    declared: bool


_BY_BYTES: Final = "magic_bytes"
_BY_NAME: Final = "file_name_and_leading_bytes"
_BASIS: Final = {
    AiModelFormat.TFLITE: Recognition("TFL3 at byte offset 4", _BY_BYTES, False),
    AiModelFormat.OPENVINO: Recognition(
        "XML root net with a version number, then layers, and a same-stem .bin",
        "header_prefix_scan",
        False,
    ),
    AiModelFormat.FLAX: Recognition("file name and first byte", _BY_NAME, True),
    AiModelFormat.COREML: Recognition("file name and first bytes", _BY_NAME, True),
    AiModelFormat.RUST_OT: Recognition("file name and ZIP signature", _BY_NAME, True),
}


def recognition_of(fmt: AiModelFormat) -> Recognition:
    """How a file of *fmt* (one of :data:`SIDECAR_ONLY_FORMATS`) is
    recognised: the one record its entry's ``format`` provenance and its
    record as another serialisation of a model both say."""
    return _BASIS[fmt]


def format_only_entry(
    fmt: AiModelFormat,
    file_name: str,
    basis: Recognition | None = None,
    reason: str = NO_READER,
) -> AiModelMetadata:
    """The entry of a file of *fmt* (one of :data:`SIDECAR_ONLY_FORMATS`):
    its format and, in the provenance, how the format was recognised
    (*basis*, default :func:`recognition_of`; ``declared`` when by name,
    never passed off as measured) and each fact that needs the weights
    (:data:`WEIGHT_FIELDS`) as ``not_measured``, for *reason* (default
    ``reader-missing``; the code of the line that said why a reader of the
    format failed, for a file whose read failed). No file is read; the
    caller sets the paths and fills the sidecars. A directory format's entry
    passes its own *basis*
    (:func:`~pitloom.extract.ai_model.directory_formats.directory_entry`)."""
    meta = AiModelMetadata(
        format_info=AiModelFormatInfo(model_format=fmt, file_name=file_name)
    )
    basis = recognition_of(fmt) if basis is None else basis
    entry = provenance_segment(provenance_source(file_name), "Field", basis.field)
    entry = provenance_segment(entry, "Method", basis.method)
    if basis.declared:
        entry = f"{entry} | {evidence_segment(DECLARED)}"
    meta.provenance["format"] = entry
    for field_name in WEIGHT_FIELDS:
        record_fact(
            meta.provenance, field_name, Fact[int].not_measured(file_name, reason)
        )
    return meta


def reader_for(fmt: AiModelFormat) -> Callable[[Path], AiModelMetadata]:
    """The reader :data:`~pitloom.extract.ai_model.reader.REGISTRY` lists for
    *fmt*: :func:`format_only_entry` of the file's name; it opens nothing."""

    def read(path: Path) -> AiModelMetadata:
        return format_only_entry(fmt, path.name)

    return read
