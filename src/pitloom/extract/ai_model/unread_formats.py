# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Model formats of a single file that Pitloom recognises by a rule of
their own, not by a suffix: TensorFlow Lite, Flax, OpenVINO IR and
``rust_model.ot``. Pitloom has a reader for TensorFlow Lite
(:mod:`pitloom.extract.ai_model.tflite`), whose ``.tflite`` suffix is a read
format's (it admits a file only with the identifier:
:func:`has_tflite_identifier`), so this rule decides a TensorFlow Lite file
under any other name only; it has none for the other three. Core ML
``.mlmodel`` is read (:mod:`pitloom.extract.ai_model.coreml`) and has no
rule here: its suffix is a read format's, admitting a file only with the
leading bytes of a ``Model`` message (:func:`has_coreml_prefix`), and the
format has no magic to tell it under another name. Which format is read is
:data:`~pitloom.extract.ai_model.format_roles.UNREAD_FORMATS`'s to say.

:func:`recognise` is a pure function of a file's leading bytes and its name:
no weight is parsed, nothing is opened. Each format has a first check that is
cheap (a magic, a name, an extension) and a second that the leading bytes
must pass; a file that fails the second is not this format and is no model,
quietly:

=============  ==============================================  ============
Format         Rule                                            Decided by
=============  ==============================================  ============
TensorFlow     bytes ``TFL3`` at offset 4                      its bytes
Lite
Flax           file name ``flax_model.msgpack`` and a first    its name,
               byte that opens a MessagePack map               then a byte
OpenVINO IR    extension ``.xml`` whose root element is        its bytes
               ``net`` with a whole-number ``version``, then
               a ``layers`` element (a bounded text scan,
               never an XML parser), and a same-stem ``.bin``
               beside it
``rust_model``  file name ``rust_model.ot`` and the ZIP        its name,
               signature ``PK\\x03\\x04``                      then bytes
=============  ==============================================  ============

A format decided by a name is named, not proved: a ZIP that is called
``rust_model.ot`` is not shown to hold ``tch`` tensors. How each was
recognised is :data:`RECOGNISED_BY`, the claim of the model's format
(:mod:`pitloom.core.model_format_entry`).

The OpenVINO IR is two files. The ``.xml`` is the model file (the entry's
name, hashes and path): it is the file whose content says what the format
is, and a project lists it as the model. The ``.bin`` holds the weights and
is a :class:`~pitloom.core.model_member.MemberFile` of the entry,
digested, which the model package ``contains``.

See also: :mod:`pitloom.extract.ai_model.reader` (detection),
:mod:`pitloom.extract.ai_model.format_roles` (what each ruling decides for
these formats) and :func:`pitloom.extract.scanner.read_model_candidate` (the
entry, its source outcome and its one ``no-reader`` line).
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.model_format_recognition import (
    BY_FILE_NAME,
    BY_SIGNATURE,
    MESSAGEPACK_MAP,
    ZIP_ARCHIVE,
    FormatRecognition,
)

__all__ = [
    "CANDIDATE_NAMES",
    "CANDIDATE_SUFFIXES",
    "NEEDS_PAIR",
    "PAIR_SUFFIX",
    "PREFIX_BYTES",
    "RECOGNISED_BY",
    "RECOGNISED_FORMATS",
    "beside",
    "could_be_unread_model",
    "has_coreml_prefix",
    "has_tflite_identifier",
    "pair_name",
    "recognise",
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
RECOGNISED_FORMATS: Final = frozenset(
    {
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
        AiModelFormat.TFLITE,
    }
)

#: How :func:`recognise` decides each format (the module docstring's
#: "Decided by"): by its bytes, or by its exact name and the generic
#: container its bytes open.
RECOGNISED_BY: Final = {
    AiModelFormat.TFLITE: FormatRecognition(AiModelFormat.TFLITE, BY_SIGNATURE),
    # Its bytes, under an ``.xml`` name with a same-stem ``.bin`` beside it.
    AiModelFormat.OPENVINO: FormatRecognition(
        AiModelFormat.OPENVINO, BY_SIGNATURE, name_needed=True
    ),
    AiModelFormat.FLAX: FormatRecognition(
        AiModelFormat.FLAX, BY_FILE_NAME, MESSAGEPACK_MAP
    ),
    AiModelFormat.RUST_OT: FormatRecognition(
        AiModelFormat.RUST_OT, BY_FILE_NAME, ZIP_ARCHIVE
    ),
}

#: The suffixes a scan (a project, a wheel, a folder target) sniffs for these
#: formats, beyond :func:`~pitloom.core.ai_metadata.model_file_suffixes`: a
#: format whose rule names the suffix (an OpenVINO IR ``.xml`` only beside
#: its ``.bin``: :func:`could_be_unread_model`). A suffix only decides what is
#: looked at, never what a file is. A folder that holds one model in several
#: serialisations (Safetensors beside Flax and ``rust_model.ot``, a Hugging
#: Face ``config.json``) still has one model:
#: :mod:`pitloom.extract._model_grouping`.
CANDIDATE_SUFFIXES: Final = frozenset({".xml"})
#: The file names a scan sniffs for the formats recognised by their exact
#: name.
CANDIDATE_NAMES: Final = frozenset({"flax_model.msgpack", "rust_model.ot"})

#: Formats whose model file needs a file beside it to be the format
#: (:func:`pair_name`).
NEEDS_PAIR: Final = frozenset({AiModelFormat.OPENVINO})
#: The suffix of the weights file beside an OpenVINO IR ``.xml``.
PAIR_SUFFIX: Final = ".bin"

_FLAX_NAME: Final = "flax_model.msgpack"
_RUST_OT_NAME: Final = "rust_model.ot"
_ZIP_LOCAL_HEADER: Final = b"PK\x03\x04"
_TFLITE_MAGIC: Final = b"TFL3"
_TFLITE_OFFSET: Final = 4
#: First bytes that open a MessagePack map: fixmap ``0x80``-``0x8f``,
#: ``map 16`` and ``map 32``.
_MAP_OPENERS: Final = frozenset({*range(0x80, 0x90), 0xDE, 0xDF})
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
    :data:`RECOGNISED_FORMATS` by its name alone: a name of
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


def has_tflite_identifier(prefix: bytes) -> bool:
    """Whether *prefix* holds the TensorFlow Lite file identifier ``TFL3``
    at offset 4 (after the root table's offset)."""
    return prefix[_TFLITE_OFFSET : _TFLITE_OFFSET + 4] == _TFLITE_MAGIC


def has_coreml_prefix(prefix: bytes) -> bool:
    """Whether *prefix* opens a Core ML ``Model`` message: its
    ``specificationVersion`` (field 1, a varint of one byte), then its
    ``description`` (field 2, length-delimited)."""
    return (
        len(prefix) >= 3
        and prefix[0] == _COREML_FIELD_1
        and prefix[1] < _VARINT_ONE_BYTE
        and prefix[2] == _COREML_FIELD_2
    )


def recognise(prefix: bytes, name: str) -> AiModelFormat | None:
    """The format of the file named *name* (a file name or POSIX path) that
    opens with *prefix* (at most :data:`PREFIX_BYTES` bytes), if it is one of
    :data:`RECOGNISED_FORMATS`; ``None`` otherwise (the module docstring has
    each rule). A pure function: no file is opened.

    An OpenVINO IR is returned for an ``.xml`` whose root is ``net``; the
    caller checks the ``.bin`` beside it (:data:`NEEDS_PAIR`,
    :func:`pair_name`), which a name and bytes cannot show."""
    path = PurePosixPath(name)
    if has_tflite_identifier(prefix):
        return AiModelFormat.TFLITE
    if path.name == _FLAX_NAME and prefix[:1] and prefix[0] in _MAP_OPENERS:
        return AiModelFormat.FLAX
    if path.name == _RUST_OT_NAME and prefix[:4] == _ZIP_LOCAL_HEADER:
        return AiModelFormat.RUST_OT
    if path.suffix.lower() == ".xml" and _opens_net(prefix):
        return AiModelFormat.OPENVINO
    return None
