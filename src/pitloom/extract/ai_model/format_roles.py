# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What each ruling of the recognised-not-read tier decides for a model
format: one named set, and the predicate that asks it, per ruling. Each
call site asks the predicate of its own ruling, never a recognition set.

The rulings are in ``working-docs/design/model-sidecar-only-tier.md``
(sections 1, 1a, 1b and 2, and the steps of section 5); these sets, with
their call sites, are in its sibling
``model-sidecar-only-tier-format-roles.md``. A file of a format in:

- :data:`UNREAD_FORMATS` (:func:`is_unread`) gets the format-only entry, its
  sidecars and one ``reader-missing`` line, through no reader, gate or
  library (section 2; step 1);
- :data:`DIRECTORY_FILE_FORMATS` (:func:`inner_file_is_own_model`), under a
  model directory, is a file of that directory's model, not a model of its
  own (ruling 2; step 3);
- :data:`NON_DEMOTING_FORMATS` (:func:`demotes_container`), in a container's
  directory, leaves it a model directory (ruling 2);
- :data:`NON_ANCHOR_FORMATS` (:func:`may_anchor`) is never the primary a
  folder's Hugging Face config describes, under which the others are listed
  (section 1; steps 2 and 3);
- :data:`SERIALISATION_FORMATS` (:func:`attached_as_serialisation`), beside
  such a primary, is listed under it as another serialisation, not read
  (section 1; step 2);
- :data:`SINGLE_MODEL_SERIALISATION_FORMATS`
  (:func:`listed_in_single_model`), beside such a primary in a single-model
  run (``loom model``), is listed under it as another serialisation, not
  read in that run, even with a reader of its own (rulings 1a and 1b: the
  tier only adds, and a reader added later takes away no file such a run
  listed; section 1: one package per model);
- :data:`PROBED_ALOUD_FORMATS` (:func:`probes_beside_quietly`), named on its
  own, has its directory's probe said in an over-cap line (ruling 1b: none
  is added beside a model read before the tier);
- :data:`LATE_BATCH_FORMATS` (:func:`built_late`) is built after every other
  element of the document, so it moves no other id (ruling 1b);
- :data:`FALLBACK_ENTRY_FORMATS` (:func:`keeps_format_only_entry`), when its
  reader fails, keeps the format-only entry, never a bare stub (choice B3).

And :data:`FORMAT_FAMILIES` (:func:`format_family`) names the formats that
are one format for ruling 5: a model directory of a format of the folder's
primary's family is never listed under it, it stays a model of its own (a
Core ML ``.mlpackage`` beside a ``.mlmodel``; choice B22).

Each set starts from the formats recognised by
:data:`~pitloom.extract.ai_model.sidecar_only.SIDECAR_ONLY_FORMATS` (the
late batch adds the directory formats,
:data:`~pitloom.extract.ai_model.directory_formats.DIRECTORY_FORMATS`).
TensorFlow Lite and Core ML ``.mlmodel`` have readers: each has left the
sets of reading, anchoring, listing as another serialisation in a scan, the
quiet probe and the late batch, and stays in those of a model directory's
files, a container that stands, the listing in a single-model run and the
fallback entry.
They are separate definitions on purpose: when a format gains a reader,
each ruling is made for it on its own (a Core ML file inside an
``.mlpackage`` stays a file of that directory while a TensorFlow Lite file
beside a Hugging Face config becomes a variant), so the format leaves the
set of each ruling that changes, in that one place, and no other behaviour
moves. Each is initialised from the recognition set, so a format newly
recognised there is unread in every ruling until one is made for it.
``tests/extract/ai_model/test_format_roles.py`` pins each set.

Whether a wheel or a download reads a format is not decided here: the
gate is :data:`~pitloom.extract.scanner_wheel.WHEEL_GATED_FORMATS` alone,
which holds no format of :data:`UNREAD_FORMATS` (nothing of theirs is read).

See also: :mod:`pitloom.extract.ai_model.sidecar_only` (the recognisers).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract.ai_model.directory_formats import DIRECTORY_FORMATS
from pitloom.extract.ai_model.sidecar_only import SIDECAR_ONLY_FORMATS

__all__ = [
    "DIRECTORY_FILE_FORMATS",
    "FALLBACK_ENTRY_FORMATS",
    "FORMAT_FAMILIES",
    "LATE_BATCH_FORMATS",
    "NON_ANCHOR_FORMATS",
    "NON_DEMOTING_FORMATS",
    "PROBED_ALOUD_FORMATS",
    "SERIALISATION_FORMATS",
    "SINGLE_MODEL_SERIALISATION_FORMATS",
    "UNREAD_FORMATS",
    "attached_as_serialisation",
    "built_late",
    "demotes_container",
    "format_family",
    "inner_file_is_own_model",
    "is_unread",
    "keeps_format_only_entry",
    "listed_in_single_model",
    "may_anchor",
    "probes_beside_quietly",
]

#: The formats with no reader: a file of one is listed by its name, digests
#: and sidecars, its weights' facts ``not_measured`` (section 2; step 1).
#: TensorFlow Lite and Core ML have their readers (choice U4).
UNREAD_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    SIDECAR_ONLY_FORMATS - {AiModelFormat.TFLITE, AiModelFormat.COREML}
)

#: The formats a file of which, under a model directory, is a file of that
#: directory's model, never a model of its own (ruling 2; step 3). Core ML
#: stays, read or not (choice B2): the ``model.mlmodel`` of an
#: ``.mlpackage`` or ``.mlmodelc`` is a file of that directory's package;
#: TensorFlow Lite too (B2's sibling): a ``.tflite`` in a SavedModel is a
#: file of it.
DIRECTORY_FILE_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    SIDECAR_ONLY_FORMATS
)

#: The formats a file of which, directly in a container's directory (a
#: SavedModel's, an Orbax step's), leaves it a model directory (ruling 2).
#: Core ML (choice B2) and TensorFlow Lite (B2's sibling) stay.
NON_DEMOTING_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(SIDECAR_ONLY_FORMATS)

#: The formats a file of which is never the primary a folder's Hugging Face
#: config describes, under which the others are listed (section 1; steps 2
#: and 3). TensorFlow Lite and Core ML, read, may be one (choice U4).
NON_ANCHOR_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    SIDECAR_ONLY_FORMATS - {AiModelFormat.TFLITE, AiModelFormat.COREML}
)

#: The formats a file of which is listed under the folder's primary as
#: another serialisation, not read (section 1; step 2). TensorFlow Lite and
#: Core ML, read, are each its own package, a variant where the variant rule
#: says so (choice B4).
SERIALISATION_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    SIDECAR_ONLY_FORMATS - {AiModelFormat.TFLITE, AiModelFormat.COREML}
)

#: The formats a file of which, beside a primary its folder's Hugging Face
#: config describes, is listed under it as another serialisation, not read,
#: in a single-model run (``loom model`` on a file or a folder), whether or
#: not Pitloom has a reader for it: such a run lists one package per model
#: (section 1), and a reader given to a format later takes away no file the
#: run listed before (rulings 1a and 1b; choice B11). Every format
#: recognised with no suffix of its own (none has ``extensions``), so never
#: one a single-model run treated as a second model: TensorFlow Lite and
#: Core ML ``.mlmodel``, each read (choice U4), stay; a format with its own
#: suffix (ONNX beside Safetensors) is no member, its own model as before.
#: Nor is such a file the folder's primary in that run
#: (:func:`~pitloom.extract._model_grouping.anchors`): a file named there
#: lists what it listed before the reader. A project or wheel scan does not
#: ask this set: there a read file is its own package, a variant where the
#: variant rule says so (choice B4).
SINGLE_MODEL_SERIALISATION_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    SIDECAR_ONLY_FORMATS
)

#: The formats a file of which, named on its own, has the probe of its
#: directory said (an over-cap line for its files or model directories):
#: the others were read before the tier, which adds no warning beside them
#: (ruling 1b). TensorFlow Lite and Core ML, read, probe as the other read
#: formats do (choice U4).
PROBED_ALOUD_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    SIDECAR_ONLY_FORMATS - {AiModelFormat.TFLITE, AiModelFormat.COREML}
)

#: The formats whose models are built after every other element of the
#: document, so that each takes the next number of its series and moves no
#: other element's id (ruling 1b). TensorFlow Lite and Core ML ``.mlmodel``
#: are built with the read models (choice B7); the Core ML directories stay.
LATE_BATCH_FORMATS: Final[frozenset[AiModelFormat]] = (
    SIDECAR_ONLY_FORMATS - {AiModelFormat.TFLITE, AiModelFormat.COREML}
) | DIRECTORY_FORMATS

#: The formats a file of which, recognised but not read (its reader failed:
#: a parse error, a bound), keeps the format-only entry a file of an unread
#: format gets, its weights' facts ``not_measured`` for that reason, never
#: a bare stub (choice B3: never thinner than before it had a reader). Every
#: recognised format: one that gains a reader stays.
FALLBACK_ENTRY_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    SIDECAR_ONLY_FORMATS
)

#: The format family of each format that shares one with another: the name
#: of the family, not of a format. Ruling 5 says two files of the same
#: format are never serialisations of each other; formats of one family are
#: one format for that ruling: the same model saved for the same runtime in
#: another shape (Core ML's specification file, its package and its
#: compiled form), never a second serialisation of the model beside it. A
#: format of no family is its own (:func:`format_family`). Asked where a
#: model directory would be listed under the folder's primary
#: (``_model_scan_plan``): one of the primary's family keeps its own
#: package, as ruling 2 keeps a bundle found by its suffix a model
#: directory (choice B22).
FORMAT_FAMILIES: Final[Mapping[AiModelFormat, str]] = MappingProxyType(
    {
        AiModelFormat.COREML: "Core ML",
        AiModelFormat.COREML_PACKAGE: "Core ML",
        AiModelFormat.COREML_COMPILED: "Core ML",
    }
)


def format_family(fmt: AiModelFormat) -> str:
    """The format family of *fmt* (:data:`FORMAT_FAMILIES`); its own name
    when it shares none. Two formats of one family are one format for
    ruling 5."""
    return FORMAT_FAMILIES.get(fmt, str(fmt))


def is_unread(fmt: AiModelFormat) -> bool:
    """Whether a file of *fmt* has no reader (:data:`UNREAD_FORMATS`)."""
    return fmt in UNREAD_FORMATS


def inner_file_is_own_model(fmt: AiModelFormat) -> bool:
    """Whether a file of *fmt* under a model directory is a model of its
    own, not a file of that directory's (:data:`DIRECTORY_FILE_FORMATS`)."""
    return fmt not in DIRECTORY_FILE_FORMATS


def demotes_container(fmt: AiModelFormat) -> bool:
    """Whether a file of *fmt* directly in a container's directory makes it
    no model directory (:data:`NON_DEMOTING_FORMATS`)."""
    return fmt not in NON_DEMOTING_FORMATS


def may_anchor(fmt: AiModelFormat) -> bool:
    """Whether a file of *fmt* may be the primary a folder's Hugging Face
    config describes (:data:`NON_ANCHOR_FORMATS`; a format that describes
    itself is the caller's to leave out)."""
    return fmt not in NON_ANCHOR_FORMATS


def attached_as_serialisation(fmt: AiModelFormat) -> bool:
    """Whether a file of *fmt* is listed under its folder's primary as
    another serialisation, not read (:data:`SERIALISATION_FORMATS`)."""
    return fmt in SERIALISATION_FORMATS


def listed_in_single_model(fmt: AiModelFormat) -> bool:
    """Whether a file of *fmt*, beside its folder's primary in a
    single-model run, is listed under it as another serialisation, not read
    in that run (:data:`SINGLE_MODEL_SERIALISATION_FORMATS`)."""
    return fmt in SINGLE_MODEL_SERIALISATION_FORMATS


def probes_beside_quietly(fmt: AiModelFormat) -> bool:
    """Whether a file of *fmt*, named on its own, has its directory probed
    quietly, saying no over-cap line (:data:`PROBED_ALOUD_FORMATS`)."""
    return fmt not in PROBED_ALOUD_FORMATS


def built_late(fmt: AiModelFormat) -> bool:
    """Whether a model of *fmt* is built after every other element of the
    document (:data:`LATE_BATCH_FORMATS`)."""
    return fmt in LATE_BATCH_FORMATS


def keeps_format_only_entry(fmt: AiModelFormat) -> bool:
    """Whether a file of *fmt* whose read failed keeps the format-only entry
    (:data:`FALLBACK_ENTRY_FORMATS`), not a bare stub."""
    return fmt in FALLBACK_ENTRY_FORMATS
