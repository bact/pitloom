# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What each rule about a recognised format with no reader decides for a
model format: one named set, and the predicate that asks it, per rule. Each
call site asks the predicate of its own rule, never a recognition set. A
file of a format in:

- :data:`UNREAD_FORMATS` (:func:`is_unread`) gets a format-only entry, its
  source outcome ``failed`` with the reason ``no-reader`` and one
  ``no-reader`` line, through no reader, gate or library;
- :data:`DIRECTORY_FILE_FORMATS` (:func:`inner_file_is_own_model`), under a
  model directory, is a file of that directory's model, not a model of its
  own;
- :data:`NON_DEMOTING_FORMATS` (:func:`demotes_container`), in a container's
  directory, leaves it a model directory;
- :data:`NON_ANCHOR_FORMATS` (:func:`may_anchor`) is not a file a folder's
  Hugging Face config describes, which decides two things at once (below);
- :data:`SERIALISATION_FORMATS` (:func:`attached_as_serialisation`), beside
  a primary, is listed under it as another serialisation, not read;
- :data:`PROBED_ALOUD_FORMATS` (:func:`probes_beside_quietly`), named on its
  own, has its directory's probe said in an over-cap line (none is said
  beside a model of a format Pitloom reads);
- :data:`LATE_BATCH_FORMATS` (:func:`built_late`) is built after every other
  element of the document, so it moves no other id.

**One set, two effects.** :func:`may_anchor` is asked in one place,
:func:`pitloom.extract._model_grouping.anchors`, whose answer two
consumers read: the primary the unread files of a folder are listed under
(``group_serialisations``); and the primary a model directory attaches to
and a demoted container's files are listed under (``_model_scan_plan.
_primaries``). A format taken out of :data:`NON_ANCHOR_FORMATS` moves both
together.

**The sets are literals**, each written out on its own: none is derived
from the formats recognised
(:data:`~pitloom.extract.ai_model.unread_formats.RECOGNISED_FORMATS`) or
from another set, so a change to one moves that rule and no other. Each of
the first six holds the four single-file formats with no reader (two of
them TensorFlow Lite as well, below), and the last those four and the four
directory formats. A format that gains a reader
leaves the set of each rule that changes for it; a format newly recognised
is added to each set by hand
(``tests/extract/ai_model/test_format_roles.py`` fails until its row is
written, and pins every set).

**TensorFlow Lite has a reader**: it has left the sets of reading,
anchoring, listing as another serialisation, the probe said aloud and the
late batch, and stays in those of a model directory's files and of a
container that stands (a TensorFlow Lite file in a model directory is a
file of that directory's model, as a file of a format with no reader is).

**Not decided by these sets** (each can overrule or pre-empt one):

- *The gate.* :data:`~pitloom.extract.scanner_wheel.WHEEL_GATED_FORMATS`
  alone decides what a wheel or a download reads. :func:`is_unread` is
  asked before it, so an unread format needs no gate; a format that leaves
  :data:`UNREAD_FORMATS` is read ungated in a wheel, a download and a Git
  URL's clone unless it is also added there (the test demands that
  decision). TensorFlow Lite is read ungated: its reader is Pitloom's
  own, bounded by a work budget, and hands the file to no library.
- *The name gate.* ``scan_candidates.is_model_candidate_name`` (a read
  format's suffix, or ``.zip``) is asked before
  :func:`inner_file_is_own_model` and :func:`demotes_container`
  (``_model_scan_plan.file_demotes``: of every file but the one a user
  gave by name, which is asked by its format whatever its name).
  Core ML, Flax, OpenVINO and ``rust_model.ot`` are recognised by their
  names, none of which passes it, so their membership of
  :data:`DIRECTORY_FILE_FORMATS` and :data:`NON_DEMOTING_FORMATS` has no
  effect on any input today; only TensorFlow Lite files reach those two
  predicates: named ``.tflite`` (a read format's suffix), under another
  name that passes the gate and that no reader's header claims (``.zip``,
  ``.bin``, ``.model``), or given by name. A ``.mlmodel`` in an
  ``.mlpackage`` stays a file of that directory by the name gate, not by
  its set.
- *Recognition.* ``reader.detect_ai_model_format_from_header`` asks
  ``unread_formats.recognise`` only for a name whose suffix is no read
  format's; ``unread_formats.NEEDS_PAIR`` (an OpenVINO ``.xml`` needs its
  ``.bin``), ``CANDIDATE_SUFFIXES`` and ``CANDIDATE_NAMES`` (what a scan
  and the ID registry's walk look at: ``is_scan_candidate``) decide
  what is found at all.
- *A named target's strictness.* ``_model_named.has_model_suffix`` (the
  suffixes of ``AiModelFormat.extensions``) decides whether a named file
  that is no model is refused or passed over.
- *Variants and the primary.* ``network_formats.NETWORK_FORMATS`` decides
  which read files are variants of a primary, and
  ``_model_grouping.PRIMARY_ORDER`` which anchor is the primary:
  :func:`may_anchor` only admits a format to that choice.
- *Self-describing formats.* :data:`SELF_DESCRIBING_FORMATS` (GGUF) is
  never an anchor, whatever :func:`may_anchor` answers.
- *The reader table and the fixtures.* ``_reader_registry.REGISTRY`` (a
  row per format whose reader gives the format-only entry);
  ``tests/_model_fixtures.UNREAD_FIXTURES``.

See also: :mod:`pitloom.extract.ai_model.unread_formats` (the recognisers).
"""

from __future__ import annotations

from typing import Final

from pitloom.core.ai_metadata import AiModelFormat

__all__ = [
    "DIRECTORY_FILE_FORMATS",
    "LATE_BATCH_FORMATS",
    "NON_ANCHOR_FORMATS",
    "NON_DEMOTING_FORMATS",
    "PROBED_ALOUD_FORMATS",
    "SELF_DESCRIBING_FORMATS",
    "SERIALISATION_FORMATS",
    "UNREAD_FORMATS",
    "attached_as_serialisation",
    "built_late",
    "demotes_container",
    "inner_file_is_own_model",
    "is_unread",
    "may_anchor",
    "probes_beside_quietly",
]

#: The formats that describe themselves: a file of one states its own
#: facts, and the config files of its folder describe the checkpoint it was
#: converted from, so no folder's config makes it the model of other files.
SELF_DESCRIBING_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {AiModelFormat.GGUF}
)

#: The formats with no reader: a file of one is listed by its name and
#: digests, with no fact from its content, before the wheel gate is asked.
#: A format taken out is read wherever it is met unless it is put in
#: ``scanner_wheel.WHEEL_GATED_FORMATS`` as well.
UNREAD_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.COREML,
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
    }
)

#: The formats a file of which, under a model directory, is a file of that
#: directory's model, never a model of its own. Asked
#: only of a file whose name passes the name gate: of these, a TensorFlow
#: Lite file alone (``.tflite``, or its bytes under ``.zip``, ``.bin`` or
#: ``.model``).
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
#: SavedModel's, an Orbax step's), leaves it a model directory.
#: Asked only of a file whose name passes the name gate, as above, or that
#: a user gave by name. A format
#: taken out should be one that :func:`may_anchor` or that describes
#: itself: else its container is left unlisted, with the line of a folder
#: that has no config.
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
#: describes, so it is not, among those: the primary the unread files are
#: listed under, or the primary a model directory or a demoted container's
#: files attach to (one answer, two effects: the module docstring). Where the folder
#: holds only such files, one of them is still the primary of the others
#: (``group_serialisations`` then chooses among the unread files met once).
NON_ANCHOR_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.COREML,
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
    }
)

#: The formats a file of which is listed under the folder's primary as
#: another serialisation, not read.
SERIALISATION_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.COREML,
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
    }
)

#: The formats a file of which, named on its own, has the probe of its
#: directory said (an over-cap line for its files or model directories):
#: beside a model of a format Pitloom reads no such warning is said.
PROBED_ALOUD_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.COREML,
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
    }
)

#: The formats whose models are built after every other element of the
#: document, so that each takes the next number of its series and moves no
#: other element's id: the unread file formats and the
#: directory formats (``directory_formats.DIRECTORY_FORMATS``).
LATE_BATCH_FORMATS: Final[frozenset[AiModelFormat]] = frozenset(
    {
        AiModelFormat.COREML,
        AiModelFormat.FLAX,
        AiModelFormat.OPENVINO,
        AiModelFormat.RUST_OT,
        AiModelFormat.COREML_COMPILED,
        AiModelFormat.COREML_PACKAGE,
        AiModelFormat.ORBAX,
        AiModelFormat.TF_SAVEDMODEL,
    }
)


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
    the caller's to leave out): a candidate for the folder's primary and
    for what a model directory or a demoted container attaches to, both
    through :func:`pitloom.extract._model_grouping.anchors`."""
    return fmt not in NON_ANCHOR_FORMATS


def attached_as_serialisation(fmt: AiModelFormat) -> bool:
    """Whether a file of *fmt* is listed under its folder's primary as
    another serialisation, not read (:data:`SERIALISATION_FORMATS`)."""
    return fmt in SERIALISATION_FORMATS


def probes_beside_quietly(fmt: AiModelFormat) -> bool:
    """Whether a file of *fmt*, named on its own, has its directory probed
    quietly, saying no over-cap line (:data:`PROBED_ALOUD_FORMATS`)."""
    return fmt not in PROBED_ALOUD_FORMATS


def built_late(fmt: AiModelFormat) -> bool:
    """Whether a model of *fmt* is built after every other element of the
    document (:data:`LATE_BATCH_FORMATS`)."""
    return fmt in LATE_BATCH_FORMATS
