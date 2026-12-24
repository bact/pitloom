# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the Hugging Face files beside a local model state of it: the facts,
each with its claim, the source outcome of a file that gave none, and the
files themselves as files of the model (:func:`fill_from_sidecars`).

The files fill only what the model file's own reader left absent: the
file's statement stands, even an empty one. A value a file states and
Pitloom takes as it is, is the originator's, ``declared``; the size of the
tokenizer's vocabulary is a count Pitloom makes of the entries it read
(``sbom-tool``, ``derived``, ``element-count``, ``measured``). The source
of each is the file, by the kind of the place it was read in
(:class:`~pitloom.extract._model_sidecar_folder.SidecarFolder`:
``companion-file``, or ``repository`` in a Git URL's clone), at a JSON
Pointer into it.

A fact SPDX 3.0.1 has no property for (the loader's model type, the
tokenizer's class, maximum length and vocabulary size) is a property of
the model, under Pitloom's own name, kept with the model's metadata as
read.

Not every file of a model format in such a folder is the model its
config describes (:func:`config_describes`). A format whose file states
its own architecture and tokenizer
(:data:`~pitloom.extract.ai_model.format_roles.SELF_DESCRIBING_FORMATS`:
GGUF) takes nothing from the folder, whose files describe the checkpoint
it was converted from; neither does a plain array file
(:data:`NOT_DESCRIBED_FORMATS`: NumPy) or a file a trainer saves beside a
checkpoint (:func:`is_training_state`: ``optimizer.pt``). For one of
these no file there is read for a fact or listed, and nothing is said
(the grouping of the folder's files still opens ``config.json`` to tell
whether it is a model's: :mod:`pitloom.extract._model_grouping`). A caller that
writes no file and no fact of the model (``loom enrich``) reads none
either.

A model none of whose own content was read takes the folder's facts, and
lists its files, only when its source outcome leaves the model file sound
(:func:`unread_file_is_sound`, the one rule): no reader for its format, a
reader not run (a Git URL's clone), a library not installed, a model
directory whose model file is a Git LFS pointer. One whose read
failed, or was refused over a limit, takes nothing: it may be no model.

What raises unexpectedly while a file is read (no failure the read
expects, as a memory exhausted) is no failure of the model file: it is
not caught here or by the model's read, and goes to the caller, as any
unexpected failure of a scan does.

See also: :mod:`pitloom.extract._model_sidecars` (the read),
:mod:`pitloom.extract.scanner` and :mod:`pitloom.extract._model_directory`
(the callers) and :mod:`pitloom.assemble.spdx3._ai_member_files` (the SPDX
mapping of the files).
"""

from __future__ import annotations

import functools
import re
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.field_origin import stated_claim
from pitloom.core.legacy_entry import record_claim
from pitloom.core.model_keys import HYPERPARAMETER_PREFIX, property_key
from pitloom.core.model_member import COMPANION_ROLE, MemberFile
from pitloom.core.scalar_text import scalar_text, text_type
from pitloom.core.source_metadata import source_metadata_value
from pitloom.extract._beside import shown_from_parent
from pitloom.extract._format_only import NO_READER
from pitloom.extract._model_sidecar_folder import SidecarFolder, sidecar_folder
from pitloom.extract._model_sidecars import (
    SIDECAR_FILES,
    SidecarCache,
)
from pitloom.extract.ai_model._content_claims import measured_claim
from pitloom.extract.ai_model.format_roles import SELF_DESCRIBING_FORMATS
from pitloom.extract.ai_model.hf_config import (
    CONFIG_FILES,
    ConfigFields,
    Stated,
    merge_fields,
)
from pitloom.extract.ai_model.hf_tokenizer import TOKENIZER_JSON, VOCABULARY_POINTER

if TYPE_CHECKING:
    from pitloom.extract._model_directory import DirectoryCandidate
    from pitloom.extract.scan_candidates import ModelCandidate

__all__ = [
    "LOADER_MODEL_TYPE_PROPERTY",
    "NOT_DESCRIBED_FORMATS",
    "SOUND_UNREAD",
    "TOKENIZER_CLASS_PROPERTY",
    "TOKENIZER_MAX_LENGTH_PROPERTY",
    "TRAINING_STATE_NAMES",
    "VOCABULARY_SIZE_PROPERTY",
    "beside_directory",
    "beside_file",
    "config_describes",
    "fill_from_sidecars",
    "fill_unread_from_sidecars",
    "is_training_state",
    "unread_file_is_sound",
]

#: The properties of a model that the files beside it give, by Pitloom's
#: own names: its loader's model type (``model_type``, the key a library
#: picks the model's loading code by; not a bare ``model_type``, a property
#: some model file readers write with another meaning), its tokenizer's
#: class, the most tokens that tokenizer is stated to take
#: (``model_max_length``) and the number of entries of its vocabulary.
LOADER_MODEL_TYPE_PROPERTY: Final = "loader_model_type"
TOKENIZER_CLASS_PROPERTY: Final = "tokenizer_class"
TOKENIZER_MAX_LENGTH_PROPERTY: Final = "tokenizer_max_length"
VOCABULARY_SIZE_PROPERTY: Final = "tokenizer_vocabulary_size"

#: The source outcomes, each with its reason, of a model file Pitloom took
#: nothing from through no fault of the file: its header confirmed the
#: format, and no reader for it exists, ran or could run; or it is a model
#: directory whose model file is a Git LFS pointer (a pointer on its own is
#: no model). Every other
#: outcome of a file that gave nothing says the file is broken or over a
#: limit, or leaves open whether it is.
SOUND_UNREAD: Final[frozenset[tuple[cm.Outcome, str]]] = frozenset(
    {
        NO_READER,
        (cm.OUTCOME_REFUSED, cm.REASON_READER_NOT_RUN),
        (cm.OUTCOME_FAILED, cm.REASON_TOOL_MISSING),
        (cm.OUTCOME_FAILED, cm.REASON_LFS_POINTER),
    }
)

#: The formats a file of which is no model a folder's Hugging Face config
#: describes: one that describes itself, and NumPy, a file of arrays (the
#: labels or the embeddings saved beside a model) with no model's shape.
NOT_DESCRIBED_FORMATS: Final[frozenset[AiModelFormat]] = SELF_DESCRIBING_FORMATS | {
    AiModelFormat.NUMPY
}
#: The files a trainer (``transformers.Trainer``) saves beside a
#: checkpoint's weights in a model format Pitloom recognises, by their
#: names (in any letter case): the state of the training run, none of them
#: the model the config describes. One process of a distributed run saves
#: its random state as ``rng_state_<rank>.pth`` (:data:`_RANKED_STATE`).
#: ``training_args.bin`` is no such file: no reader claims it.
TRAINING_STATE_NAMES: Final = frozenset(
    {"optimizer.pt", "rng_state.pth", "scaler.pt", "scheduler.pt"}
)
_RANKED_STATE: Final = re.compile(r"rng_state_[0-9]+\.pth")


def is_training_state(name: str) -> bool:
    """Whether the file named *name* (a bare name) is one a trainer saves
    beside a checkpoint: :data:`TRAINING_STATE_NAMES`, compared without
    letter case."""
    folded = name.casefold()
    return folded in TRAINING_STATE_NAMES or bool(_RANKED_STATE.fullmatch(folded))


def config_describes(model_format: AiModelFormat, name: str) -> bool:
    """Whether the Hugging Face files of a folder describe the model file
    or directory named *name* (a bare name) of *model_format* there: not
    one of :data:`NOT_DESCRIBED_FORMATS`, nor a trainer's state
    (:func:`is_training_state`). Every other model takes the folder's
    facts, a second checkpoint in one folder too: the files do not say
    which they mean (nor do ``ema.pt``, an adapter's weights or a second
    checkpoint's file say they are another model)."""
    return model_format not in NOT_DESCRIBED_FORMATS and not is_training_state(name)


def unread_file_is_sound(outcomes: Iterable[cm.SourceOutcome]) -> bool:
    """Whether a model file Pitloom took nothing from is sound, told from
    *outcomes*, those recorded of it: there is one, and each is one of
    :data:`SOUND_UNREAD`. With none (a scan budget spent) nothing says so.
    The one rule for whether such a model takes the facts of the files
    beside it."""
    stated = [(found.outcome, found.reason) for found in outcomes]
    return bool(stated) and all(pair in SOUND_UNREAD for pair in stated)


def beside_file(
    candidate: ModelCandidate, model_format: AiModelFormat
) -> SidecarFolder | None:
    """The files beside *candidate*'s model file of *model_format*, when
    it is a file on disk whose producer knows what is beside it and that
    the files describe (:func:`config_describes`); ``None`` otherwise (an
    archive member has none read)."""
    path = candidate.read_path
    present = candidate.beside.sibling
    if path is None or present is None:
        return None
    if not config_describes(model_format, path.name):
        return None
    return sidecar_folder(
        path.parent,
        candidate.physical_path,
        present,
        path_of=candidate.beside.located,
        measured=candidate.beside.measured,
        root=candidate.beside.root,
    )


def beside_directory(candidate: DirectoryCandidate) -> SidecarFolder | None:
    """The files beside the model directory *candidate* (in its parent),
    when it is one on disk whose producer knows what is beside it and that
    the files describe (:func:`config_describes`); ``None`` otherwise (in
    a wheel; a Git URL's clone root, whose parent is no part of the
    repository)."""
    path = candidate.read_path
    if path is None or candidate.sibling is None:
        return None
    if not config_describes(candidate.model_format, Path(path).name):
        return None
    return sidecar_folder(
        Path(path).parent,
        shown_from_parent(candidate.physical_path, path),
        candidate.sibling,
        root=candidate.root,
    )


def _stated(folder: SidecarFolder, stated: Stated, field: str) -> cm.Claim:
    """The claim that the file of *folder* states *field* as *stated*
    holds it."""
    return stated_claim(field, folder.source(stated.file, stated.pointer))


def _set_property(
    meta: AiModelMetadata, name: str, value: Any, claim: Callable[[str], cm.Claim]
) -> None:
    """Record *value* as the property *name* of *meta*, with the claim
    *claim* makes for its field, unless the model file states a property
    of that name: in ``properties`` as text and in ``raw_metadata``, typed,
    as a reader records one."""
    if name in meta.properties or name in meta.raw_metadata:
        return
    meta.properties[name] = scalar_text(value)
    meta.raw_metadata[name] = source_metadata_value(value)
    kind = text_type(value)
    if kind is not None:
        meta.raw_metadata_types[name] = kind
    record_claim(meta.provenance, claim(property_key(name)))


def _fill(meta: AiModelMetadata, fields: ConfigFields, folder: SidecarFolder) -> None:
    """Fill each field of *meta* that is absent (``None``, or a key not in
    its map) from *fields*, each with its claim; a value the model file
    states, even an empty one, stays."""
    if meta.type_of_model is None and fields.type_of_model is not None:
        meta.type_of_model = fields.type_of_model.value
        record_claim(
            meta.provenance, _stated(folder, fields.type_of_model, "type_of_model")
        )
    if meta.architecture is None and fields.architecture is not None:
        meta.architecture = fields.architecture.value
        record_claim(
            meta.provenance, _stated(folder, fields.architecture, "architecture")
        )
    for name, stated in (
        (LOADER_MODEL_TYPE_PROPERTY, fields.loader_model_type),
        (TOKENIZER_CLASS_PROPERTY, fields.tokenizer_class),
        (TOKENIZER_MAX_LENGTH_PROPERTY, fields.tokenizer_max_length),
    ):
        if stated is not None:
            _set_property(
                meta,
                name,
                stated.value,
                functools.partial(_stated, folder, stated),
            )
    # Sorted: the files' own key order must not change the output bytes.
    for key in sorted(fields.hyperparameters):
        if key not in meta.hyperparameters:
            stated = fields.hyperparameters[key]
            meta.hyperparameters[key] = stated.value
            field = f"{HYPERPARAMETER_PREFIX}.{key}"
            record_claim(meta.provenance, _stated(folder, stated, field))


def _fill_vocabulary(
    meta: AiModelMetadata, size: object, folder: SidecarFolder
) -> None:
    """Record *size*, the number of entries of the vocabulary
    ``tokenizer.json`` holds (``None``: none counted), a count Pitloom
    makes of the entries it read in full: measured."""
    if not isinstance(size, int):
        return
    source = folder.source(TOKENIZER_JSON, VOCABULARY_POINTER)
    _set_property(
        meta,
        VOCABULARY_SIZE_PROPERTY,
        size,
        functools.partial(
            measured_claim, source=source, technique=cm.TECHNIQUE_ELEMENT_COUNT
        ),
    )


def fill_from_sidecars(
    meta: AiModelMetadata,
    folder: SidecarFolder | None,
    cache: SidecarCache | None = None,
) -> None:
    """Fill what *meta*, the entry of a local model, leaves absent from the
    Hugging Face files of *folder* (see the module docstring); record the
    source outcome of each file there that gave no fact, in name order;
    and add each file there to the model's member files (role
    ``companion``) with its measured digests. Nothing for no folder (an
    archive member; a file the folder's files do not describe; a caller
    that lists no file of the model). The files are read through *cache*,
    the scan's (a new one when none is given: one model). Called once per
    model, before its entries are capped and its text settled."""
    if folder is None:
        return
    cache = cache or SidecarCache()
    kept: dict[str, object] = {}
    members: list[MemberFile] = []
    for name in SIDECAR_FILES:
        read = cache.read(folder, name)
        kept[name] = read.facts
        if read.problem is not None:
            meta.source_outcome.append(
                cm.SourceOutcome(
                    source=folder.source(name),
                    outcome=read.problem.outcome,
                    reason=read.problem.reason,
                    note=read.problem.note,
                )
            )
        if read.listed is not None:
            file = read.listed
            members.append(
                MemberFile(
                    name,
                    COMPANION_ROLE,
                    file.sha256,
                    file.sha512,
                    file.size,
                    unmeasured=file.unmeasured,
                    lfs_oid=file.lfs_oid,
                )
            )
    fields = (kept[name] for name in CONFIG_FILES)
    _fill(
        meta,
        merge_fields(part for part in fields if isinstance(part, ConfigFields)),
        folder,
    )
    _fill_vocabulary(meta, kept[TOKENIZER_JSON], folder)
    if members:
        meta.member_files = sorted(
            [*meta.member_files, *members], key=lambda f: (f.role, f.name)
        )


def fill_unread_from_sidecars(
    meta: AiModelMetadata,
    folder: SidecarFolder | None,
    cache: SidecarCache | None = None,
) -> bool:
    """:func:`fill_from_sidecars` of *meta*, the entry of a model Pitloom
    took nothing from, when its file is sound by the source outcomes *meta*
    holds (:func:`unread_file_is_sound`); whether the files of *folder* were
    read for it (its text is then the folder's, to be settled)."""
    if folder is None or not unread_file_is_sound(meta.source_outcome):
        return False
    fill_from_sidecars(meta, folder, cache)
    return True
