# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One model in several serialisations in one directory:
``serialization-ambiguous`` (which file is the model: the serialisations
Pitloom does not read listed as files of the model's package, and a file
named on its own whose directory's model is another serialisation); with
``/marker``, a SavedModel or Orbax marker in a directory that is no model
directory; with ``/nested``, a model directory inside another, whose files
are the outer one's; with ``/in-directory``, a model file named on its own that
is in a model directory Pitloom reads.

See also: :mod:`pitloom.extract._model_grouping` (the grouping rule and the
one helper that says these lines).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import Line, Message

#: The release that first prints this code.
_SINCE: Final = "0.26.0"

#: The model's other serialisations, not read, listed as files of its
#: package: once per model.
SERIALISATIONS_LISTED_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: %(number)s other serialisation(s) of this model "
    "beside it, not read (%(formats)s); listed as files of its package",
)
#: A file named on its own that is not its directory's model: listed as named.
SERIALISATIONS_NAMED_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: another serialisation of this model, %(files)s, "
    "is its directory's model; listed as its own model, as named",
)
#: A SavedModel or Orbax marker in a directory beside a model file Pitloom
#: reads, with no evidence they are one model: no model directory.
CONTAINER_NOT_GROUPED_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: holds a marker of the format %(format)s "
    "beside a model file of a format Pitloom reads, and no Hugging Face "
    "config.json makes them one model; not listed as a model, its files left "
    "as they are",
)
#: The same marker beside model files Pitloom reads that each describe
#: themselves (GGUF): the folder's Hugging Face config.json describes none.
CONTAINER_BESIDE_SELF_DESCRIBING_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: holds a marker of the format %(format)s "
    "beside a model file of a format that describes itself (GGUF), which the "
    "directory's config.json does not describe; not listed as a model, its "
    "files left as they are",
)
#: The same marker beside the read model file that would list its files,
#: whose read gave no entry (said after the read).
CONTAINER_PRIMARY_NO_ENTRY_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: holds a marker of the format %(format)s "
    "beside %(files)s, whose model would list its files but gave no entry; "
    "not listed as a model, its files left as they are",
)
#: The same marker in a Python package or project directory.
CONTAINER_IN_PACKAGE_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: holds a marker of the format %(format)s "
    "but is a Python package or project directory; not listed as a model, its "
    "files left as they are",
)
SERIALISATION_AMBIGUOUS: Final = Message(
    code="serialization-ambiguous",
    condition="ambiguous",
    lines=(SERIALISATIONS_LISTED_LINE, SERIALISATIONS_NAMED_LINE),
    summary="A directory holds one model in several serialisations (model files "
    "of different formats in one directory whose config.json is a Hugging "
    "Face model config), some in a format Pitloom recognises but does not "
    "read (Flax, OpenVINO IR, rust_model.ot, a model directory).",
    did="Listed the model once, as the package of its primary serialisation "
    "(by format: safetensors, GGUF, ONNX, PyTorch, then the others by format "
    "name; then by path; a GGUF file, which describes itself, is not the "
    "primary of the others), and each other serialisation not read as a file "
    "that package contains, with its measured hashes and its format in the "
    "file's comment; said once per model, with no no-reader line for "
    "those files. A model directory or container is listed by the files a "
    "walk of it read, as a model directory of its own is: more files or "
    "levels than a walk lists, a directory that could not be listed or a "
    "file that could not be read is said in its own WARNING: (over-cap, "
    "dir-unlistable, file-unreadable), and the files read are listed. A "
    "serialisation that Pitloom reads stays its own model. A file "
    "named on its own that is not its directory's model is listed as its own "
    "model, as named, and the line names the directory's model.",
    effect="none",
    actor="none",
    advice="The model's facts come from the serialisation that was read (or, "
    "with none read, from the files beside it), and its other serialisations "
    "are listed as its files; nothing is missing unless a WARNING: of the "
    "same run says a listing was cut. Mention it only when the user "
    "asks why a file is not its own model; a file named on its own is always "
    "listed as its own model.",
    subject_key="FILE",
    since=_SINCE,
)

SERIALISATION_AMBIGUOUS_MARKER: Final = Message(
    code="serialization-ambiguous/marker",
    condition="ambiguous",
    lines=(
        CONTAINER_NOT_GROUPED_LINE,
        CONTAINER_BESIDE_SELF_DESCRIBING_LINE,
        CONTAINER_PRIMARY_NO_ENTRY_LINE,
        CONTAINER_IN_PACKAGE_LINE,
    ),
    summary="A SavedModel or Orbax marker is in a directory that is no model "
    "directory (a model file Pitloom reads is in it, or it is a Python "
    "package).",
    did="A SavedModel or Orbax marker in a Python package, or beside a model "
    "file Pitloom reads with no Hugging Face config.json, does not make its "
    "directory a model: the read model file is listed as its own model and the "
    "marker's files are left as they are (with the config.json, the marker's "
    "own files are files of that model's package; not when the only model "
    "files read there are GGUF, which the config does not describe, nor when "
    "that model file gave no entry, each said in its own line).",
    effect="none",
    actor="none",
    advice="The read model file is listed as its own model and the marker's files are "
    "left as they are; nothing is missing. Mention it only when the user asks "
    "why the directory is not its own model.",
    subject_key="FILE",
    since=_SINCE,
)

#: A model directory inside another: the outermost owns its files.
NESTED_DIRECTORY_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: laid out as a %(format)s model directory inside "
    "the model directory %(files)s; not listed as a model, its files listed as "
    "the outer directory's",
)
#: A model file named on its own that is the model of the directory it is in.
NAMED_IN_DIRECTORY_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: a file of the %(format)s model directory %(files)s; "
    "listed as its own model, as named, without the directory's other files",
)
SERIALISATION_AMBIGUOUS_NESTED: Final = Message(
    code="serialization-ambiguous/nested",
    condition="ambiguous",
    lines=(NESTED_DIRECTORY_LINE,),
    summary="A directory laid out as a model directory (a Core ML .mlpackage "
    "or .mlmodelc, a TensorFlow SavedModel, an Orbax checkpoint step) lies "
    "inside another model directory.",
    did="Listed the outermost model directory as the one model: each file "
    "under it, the inner directory's files and any model file of a format "
    "Pitloom reads included, is a file of its package only, and nothing in "
    "it is looked at as a model of its own; said once per inner directory "
    "each time the outer directory's files are listed.",
    effect="none",
    actor="none",
    advice="The outer model directory is listed with every file in it; "
    "nothing is missing. Mention it only when the user asks why the inner "
    "directory, or a model file in it, is not its own model; to have it "
    "listed as one, they name it on its own (loom model DIR). Named so, a "
    "SavedModel or Orbax directory that holds a model file Pitloom reads is "
    "no model directory: that file is read as the model "
    "(serialization-ambiguous/marker).",
    subject_key="FILE",
    since="0.26.0",
)

SERIALISATION_AMBIGUOUS_IN_DIRECTORY: Final = Message(
    code="serialization-ambiguous/in-directory",
    condition="ambiguous",
    lines=(NAMED_IN_DIRECTORY_LINE,),
    summary="A Core ML model file (.mlmodel) named on its own is a file of a "
    "Core ML .mlpackage.",
    did="Read the file and listed it as its own model, as named; the package's "
    "other files, its weights among them, are neither listed nor hashed.",
    effect="none",
    actor="none",
    advice="The file was listed as the user named it. Mention it when they "
    "want the whole model, its weight files included: they name the package "
    "the line names instead (loom model DIR).",
    subject_key="FILE",
    since=_SINCE,
)

ENTRIES: Final = (
    SERIALISATION_AMBIGUOUS,
    SERIALISATION_AMBIGUOUS_MARKER,
    SERIALISATION_AMBIGUOUS_NESTED,
    SERIALISATION_AMBIGUOUS_IN_DIRECTORY,
)
