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
(:class:`~pitloom.extract._model_sidecars.SidecarFolder`:
``companion-file``, or ``repository`` in a Git URL's clone), at a JSON
Pointer into it.

A fact SPDX 3.0.1 has no property for (the model family, the tokenizer's
class and vocabulary size) is a property of the model, under Pitloom's own
name, kept with the model's metadata as read.

A format whose file states its own architecture and tokenizer
(:data:`~pitloom.extract.ai_model.format_roles.SELF_DESCRIBING_FORMATS`:
GGUF) takes nothing from the folder, whose files describe the checkpoint
it was converted from: no file there is read or listed for it.

See also: :mod:`pitloom.extract._model_sidecars` (the read),
:mod:`pitloom.extract.scanner` and :mod:`pitloom.extract._model_directory`
(the callers) and :mod:`pitloom.assemble.spdx3._ai_member_files` (the SPDX
mapping of the files).
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata, source_metadata_value
from pitloom.core.field_origin import stated_claim
from pitloom.core.legacy_entry import record_claim
from pitloom.core.model_keys import HYPERPARAMETER_PREFIX, property_key
from pitloom.core.model_member import COMPANION_ROLE, MemberFile
from pitloom.core.scalar_text import scalar_text, text_type
from pitloom.extract._beside import shown_from_parent
from pitloom.extract._model_sidecars import (
    PARSED_FILES,
    SIDECAR_FILES,
    SidecarCache,
    SidecarFolder,
    sidecar_folder,
)
from pitloom.extract.ai_model._content_claims import measured_claim
from pitloom.extract.ai_model.format_roles import SELF_DESCRIBING_FORMATS
from pitloom.extract.ai_model.hf_config import (
    CONFIG_FILE,
    GENERATION_CONFIG_FILE,
    TOKENIZER_CONFIG_FILE,
    ConfigFields,
    Stated,
    config_fields,
)
from pitloom.extract.ai_model.hf_tokenizer import (
    TOKENIZER_JSON,
    VOCABULARY_POINTER,
    vocabulary_size,
)

if TYPE_CHECKING:
    from pitloom.extract._model_directory import DirectoryCandidate
    from pitloom.extract.scan_candidates import ModelCandidate

__all__ = [
    "MODEL_FAMILY_PROPERTY",
    "TOKENIZER_CLASS_PROPERTY",
    "VOCABULARY_SIZE_PROPERTY",
    "beside_directory",
    "beside_file",
    "fill_from_sidecars",
]

#: The properties of a model that the files beside it give, by Pitloom's
#: own names: its family (``model_type``), its tokenizer's class and the
#: number of entries of its tokenizer's vocabulary.
MODEL_FAMILY_PROPERTY: Final = "model_family"
TOKENIZER_CLASS_PROPERTY: Final = "tokenizer_class"
VOCABULARY_SIZE_PROPERTY: Final = "tokenizer_vocabulary_size"


def beside_file(candidate: ModelCandidate) -> SidecarFolder | None:
    """The files beside *candidate*'s model file, when it is a file on
    disk whose producer knows what is beside it (an archive member has
    none read: ``None``)."""
    path = candidate.read_path
    present = candidate.beside.sibling
    if path is None or present is None:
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
    when it is one on disk whose producer knows what is beside it; ``None``
    otherwise (in a wheel; a Git URL's clone root, whose parent is no part
    of the repository)."""
    path = candidate.read_path
    if path is None or candidate.sibling is None:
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
        (MODEL_FAMILY_PROPERTY, fields.model_family),
        (TOKENIZER_CLASS_PROPERTY, fields.tokenizer_class),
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
    meta: AiModelMetadata,
    tokenizer_json: Mapping[str, Any] | None,
    folder: SidecarFolder,
) -> None:
    """Record the size of the vocabulary *tokenizer_json* holds, a count
    Pitloom makes of the entries it read in full: measured."""
    size = vocabulary_size(tokenizer_json)
    if size is None:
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
    *,
    listed: bool = True,
) -> None:
    """Fill what *meta*, the entry of a local model, leaves absent from the
    Hugging Face files of *folder* (see the module docstring); record the
    source outcome of each file there that gave no fact, in name order;
    and, when *listed*, add each file there to the model's member files
    (role ``companion``) with its measured digests. Nothing for no folder
    (an archive member) or for a format that describes itself. The files
    are read through *cache*, the scan's (a new one when none is given:
    one model). Called once per model, before its entries are capped and
    its text settled."""
    if folder is None or meta.format_info.model_format in SELF_DESCRIBING_FORMATS:
        return
    cache = cache or SidecarCache()
    parsed: dict[str, Mapping[str, Any] | None] = dict.fromkeys(PARSED_FILES)
    members: list[MemberFile] = []
    for name in SIDECAR_FILES:
        read = cache.read(folder, name, listed=listed)
        if name in parsed:
            parsed[name] = read.data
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
                )
            )
    _fill(
        meta,
        config_fields(
            parsed[CONFIG_FILE],
            parsed[GENERATION_CONFIG_FILE],
            parsed[TOKENIZER_CONFIG_FILE],
        ),
        folder,
    )
    _fill_vocabulary(meta, parsed[TOKENIZER_JSON], folder)
    if members:
        meta.member_files = sorted(
            [*meta.member_files, *members], key=lambda f: (f.role, f.name)
        )
