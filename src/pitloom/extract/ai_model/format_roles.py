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
- :data:`NON_ANCHOR_FORMATS` (:func:`may_anchor`) is not a file a folder's
  Hugging Face config describes (section 1; steps 2 and 3), which decides
  three things at once (below);
- :data:`SERIALISATION_FORMATS` (:func:`attached_as_serialisation`), beside
  a primary, is listed under it as another serialisation, not read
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

**One set, three effects.** :func:`may_anchor` is asked in one place,
:func:`pitloom.extract._model_grouping.anchors`, whose answer three
consumers read: the primary the unread files of a folder are listed under
(``group_serialisations``); the primary a model directory attaches to and
a demoted container's files are listed under (``_model_scan_plan.
_primaries``); and the members of a variant set (``_model_variants.
variant_sets``). A format taken out of :data:`NON_ANCHOR_FORMATS` moves
all three together (TensorFlow Lite and Core ML have: choice U4). In a
single-model run ``anchors`` asks :func:`listed_in_single_model` as well.

**The sets are literals**, each written out on its own: none is derived
from the formats recognised
(:data:`~pitloom.extract.ai_model.sidecar_only.SIDECAR_ONLY_FORMATS`) or
from another set, so a change to one moves that ruling and no other.
TensorFlow Lite and Core ML ``.mlmodel`` have readers: each has left the
sets of reading, anchoring, listing as another serialisation in a scan, the
quiet probe and the late batch, and stays in those of a model directory's
files, a container that stands, the listing in a single-model run and the
fallback entry. Every set holds the three other formats recognised but not
read, and the late batch the four directory formats as well (the Core ML
directories stay there). A format
that gains a reader leaves the set of each ruling that changes for it; a
format newly recognised is added to each set by hand
(``tests/extract/ai_model/test_format_roles.py`` fails until its row is
written, and pins every set).

**Not decided by these sets** (each can overrule or pre-empt one):

- *The gate.* :data:`~pitloom.extract.scanner_wheel.WHEEL_GATED_FORMATS`
  alone decides what a wheel or a download reads. :func:`is_unread` is
  asked before it, so an unread format needs no gate; a format that leaves
  :data:`UNREAD_FORMATS` is read ungated in a wheel, a download and a Git
  URL's clone unless it is also added there (the test demands that
  decision). TensorFlow Lite and Core ML ``.mlmodel`` are read ungated:
  the reader of each is Pitloom's own, bounded by a work budget, and hands
  the file to no library.
- *The name gate.* ``scan_candidates.is_model_candidate_name`` (a read
  format's suffix, or ``.zip``) is asked before
  :func:`inner_file_is_own_model` and :func:`demotes_container`
  (``_model_scan_plan.file_demotes``, for a scan and a named file alike).
  Core ML, Flax, OpenVINO and ``rust_model.ot`` are recognised by their
  names, none of which passes it, so their membership of
  :data:`DIRECTORY_FILE_FORMATS` and :data:`NON_DEMOTING_FORMATS` has no
  effect on any input today; only TensorFlow Lite bytes under ``.zip``
  reach those two predicates. A ``.mlmodel`` in an ``.mlpackage`` stays a
  file of that directory by the name gate, not by its set.
- *Recognition.* ``reader.detect_ai_model_format_from_header`` asks
  ``sidecar_only.recognise`` only for a name whose suffix is no read
  format's; ``sidecar_only.NEEDS_PAIR`` (an OpenVINO ``.xml`` needs its
  ``.bin``), ``CANDIDATE_SUFFIXES`` and ``CANDIDATE_NAMES`` (what a scan
  and the ID registry's walk look at: ``is_scan_candidate_name``) decide
  what is found at all.
- *A named target's strictness.* ``_model_named.has_model_suffix`` (the
  suffixes of ``AiModelFormat.extensions``) decides whether a named file
  that is no model is refused or passed over.
- *Variants and the primary.* ``_model_variants.VARIANT_FORMATS`` decides
  which read files are variants of a primary, and
  ``_model_grouping.PRIMARY_ORDER`` which anchor is the primary:
  :func:`may_anchor` only admits a format to that choice. A TensorFlow
  Lite or Core ML file is a variant by both: a move here and one there
  (choice B4).
- *Self-describing formats.* ``_hf_sidecar.SELF_DESCRIBING_FORMATS``
  (GGUF) is never an anchor, whatever :func:`may_anchor` answers.
- *The reader table and the fixtures.* ``reader.REGISTRY`` and
  ``sidecar_only.reader_for`` (one stub per format, replaced by its
  reader); ``tests/_model_fixtures.UNREAD_FIXTURES``.

See also: :mod:`pitloom.extract.ai_model.sidecar_only` (the recognisers).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat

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
#: and sidecars, its weights' facts ``not_measured``, before the wheel gate
#: is asked (section 2; step 1). A format taken out is read wherever it is
#: met unless it is put in ``scanner_wheel.WHEEL_GATED_FORMATS`` as well.
#: TensorFlow Lite and Core ML have their readers (choice U4), ungated:
#: each is Pitloom's own bounded reader, with a work budget and no library.
UNREAD_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
    }
)

#: The formats a file of which, under a model directory, is a file of that
#: directory's model, never a model of its own (ruling 2; step 3). Asked
#: only of a file whose name passes the name gate: of these, TensorFlow
#: Lite bytes under ``.zip`` alone. Core ML
#: stays, read or not (choice B2): the ``model.mlmodel`` of an
#: ``.mlpackage`` or ``.mlmodelc`` is a file of that directory's package;
#: TensorFlow Lite too (B2's sibling): a ``.tflite`` in a SavedModel is a
#: file of it.
DIRECTORY_FILE_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.COREML,
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
        AiModelFormat.TFLITE,
    }
)

#: The formats a file of which, directly in a container's directory (a
#: SavedModel's, an Orbax step's), leaves it a model directory (ruling 2).
#: Asked only of a file whose name passes the name gate, as above. A format
#: taken out should be one that :func:`may_anchor` or that describes
#: itself: else its container is left unlisted, with the line of a folder
#: that has no config. Core ML (choice B2) and TensorFlow Lite (B2's
#: sibling) stay.
NON_DEMOTING_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.COREML,
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
        AiModelFormat.TFLITE,
    }
)

#: The formats a file of which is no file a folder's Hugging Face config
#: describes (section 1; steps 2 and 3), so it is not, among those: the
#: primary the unread files are listed under, the primary a model directory
#: or a demoted container's files attach to, or a member of a variant set
#: (one answer, three effects: the module docstring). Where the folder
#: holds only such files, one of them is still the primary of the others
#: (``group_serialisations`` then chooses among the unread files met once).
#: TensorFlow Lite and Core ML, read, may be one (choice U4).
NON_ANCHOR_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
    }
)

#: The formats a file of which is listed under the folder's primary as
#: another serialisation, not read (section 1; step 2). TensorFlow Lite and
#: Core ML, read, are each its own package, a variant where the variant rule
#: says so (choice B4).
SERIALISATION_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
    }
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
    {
        AiModelFormat.COREML,
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
        AiModelFormat.TFLITE,
    }
)

#: The formats a file of which, named on its own, has the probe of its
#: directory said (an over-cap line for its files or model directories):
#: the others were read before the tier, which adds no warning beside them
#: (ruling 1b). TensorFlow Lite and Core ML, read, probe as the other read
#: formats do (choice U4).
PROBED_ALOUD_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
    }
)

#: The formats whose models are built after every other element of the
#: document, so that each takes the next number of its series and moves no
#: other element's id (ruling 1b): the unread file formats and the
#: directory formats (``directory_formats.DIRECTORY_FORMATS``). TensorFlow
#: Lite and Core ML ``.mlmodel`` are built with the read models (choice
#: B7); the Core ML directories stay.
LATE_BATCH_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
        AiModelFormat.COREML_COMPILED,
        AiModelFormat.COREML_PACKAGE,
        AiModelFormat.ORBAX,
        AiModelFormat.TF_SAVEDMODEL,
    }
)

#: The formats a file of which, recognised but not read (its reader failed:
#: a parse error, a bound), keeps the format-only entry a file of an unread
#: format gets, its weights' facts ``not_measured`` for that reason, never
#: a bare stub (choice B3: never thinner than before it had a reader). Every
#: recognised format: one that gains a reader stays.
FALLBACK_ENTRY_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.COREML,
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
        AiModelFormat.TFLITE,
    }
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
    no model directory (:data:`NON_DEMOTING_FORMATS`). Call sites ask it
    through :func:`pitloom.extract._model_scan_plan.file_demotes`, which
    asks the file's name first."""
    return fmt not in NON_DEMOTING_FORMATS


def may_anchor(fmt: AiModelFormat) -> bool:
    """Whether a file of *fmt* is one a folder's Hugging Face config may
    describe (:data:`NON_ANCHOR_FORMATS`; a format that describes itself is
    the caller's to leave out): a candidate for the folder's primary, for
    what a model directory or a demoted container attaches to, and for a
    variant set, all three through
    :func:`pitloom.extract._model_grouping.anchors`."""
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
