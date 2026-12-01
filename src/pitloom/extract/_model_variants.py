# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read model files that are serialisations of one model: each stays its own
entry, as before, and the scan records which entry is the primary of the
set and which are its variants (:class:`~pitloom.core.model_variant.
VariantSet`). The one rule of every scan (project, wheel, hook, library),
through the plan (:func:`~pitloom.extract._model_scan_plan.plan_scan`).

**Same model**: the evidence that groups an unread file
(:mod:`pitloom.extract._model_grouping`), no other. The files lie directly in
one directory (in the distribution and on disk) whose ``config.json`` is a
Hugging Face model config, and the config describes them: a format that
describes itself (GGUF,
:data:`~pitloom.extract._hf_sidecar.SELF_DESCRIBING_FORMATS`) is no variant,
as it takes no unread file either.

**Primary**: the folder's primary read file, the one an unread file is
listed under (the first by :func:`~pitloom.extract._model_grouping.
member_order`). **Variants**: every other read file the config describes
whose format is met once there. Two files of one format are never variants
of each other, and neither is a variant of the primary: one of them may be
a part of a model (a shard), not a model. When the primary's own format is
met twice, the primary is such a part, so the folder has no set.

Only a format that stores a network's weights or graph
(:data:`VARIANT_FORMATS`, TensorFlow Lite and Core ML ``.mlmodel`` among
them) is in a set: an array or a classical model beside the config (NumPy,
fastText, CRFsuite) is not claimed to be the model the config describes;
where the primary is of such a format, the folder has no set.

**The name is evidence too** (:func:`named_alike`): a count of formats does
not tell a model from what a trainer saves beside it (``optimizer.pt``,
``scheduler.pt``, ``rng_state.pth`` beside ``model.safetensors`` and its
``config.json``). A read file is a variant of the primary only when its
stem is the primary's (``model.safetensors`` and ``model.onnx``) or both
names are Hugging Face conventional weight file names
(:data:`CONVENTIONAL_WEIGHT_NAMES`: ``model.safetensors``, ``tf_model.h5``,
``model.onnx``, ``model.tflite`` and the names Keras and PyTorch save,
``model.h5``, ``model.keras``, ``model.pt``, ``model.pth``); names are
compared exactly, as those tools write them.

A file whose read gave no entry is left out of its set; a set whose primary
gave none is no set (its primary is not chosen again).

See also: :mod:`pitloom.assemble.spdx3._ai_variants` (the SPDX mapping).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import PurePosixPath
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.model_variant import VariantFile, VariantSet
from pitloom.extract._model_grouping import (
    Folder,
    Key,
    Member,
    anchors,
    member_order,
)

__all__ = [
    "CONVENTIONAL_WEIGHT_NAMES",
    "VARIANT_FORMATS",
    "named_alike",
    "record_variants",
    "variant_sets",
]

VARIANT_FORMATS: Final = frozenset(
    {
        AiModelFormat.COREML,  # choice B4: a model specification, read
        AiModelFormat.HDF5,
        AiModelFormat.KERAS,
        AiModelFormat.ONNX,
        AiModelFormat.PYTORCH,
        AiModelFormat.PYTORCH_PT2,
        AiModelFormat.SAFETENSORS,
        AiModelFormat.TFLITE,  # choice B4: weights and graph, read
    }
)

#: The Hugging Face conventional weight file names of formats Pitloom reads:
#: the names the libraries write for one model, whatever their stems.
#: Source: ``transformers.utils`` (``SAFE_WEIGHTS_NAME`` =
#: ``model.safetensors``, ``TF2_WEIGHTS_NAME`` = ``tf_model.h5``), Optimum's
#: exporters (``ONNX_WEIGHTS_NAME`` = ``model.onnx``; the TF Lite exporter's
#: ``model.tflite``, ``optimum/exporters/tflite/__main__.py`` of Optimum
#: 1.23.3), and the ``model`` stem
#: Hub repositories give Keras (``model.keras``, ``model.h5``) and PyTorch
#: (``model.pt``, ``model.pth``) saves. ``pytorch_model.bin`` is left out:
#: Pitloom does not read a ``.bin`` as PyTorch (no magic proves it), so it is
#: never a read file of a set. Core ML has none: Hugging Face's ``exporters``
#: writes an ``.mlpackage`` (a directory, ``Model.mlpackage`` by default,
#: ``coreml/<task>/float32_model.mlpackage`` on the Hub), and the
#: ``coreml_model.mlmodel`` at the root of ``distilbert/distilgpt2`` was
#: uploaded by hand from ``swift-coreml-transformers`` (its pull request 6),
#: one repository's name, not a library's.
CONVENTIONAL_WEIGHT_NAMES: Final = frozenset(
    {
        "model.h5",
        "model.keras",
        "model.onnx",
        "model.pt",
        "model.pth",
        "model.safetensors",
        "model.tflite",
        "tf_model.h5",
    }
)


def named_alike(primary: Key, other: Key) -> bool:
    """Whether the file names of *primary* and *other* (by distribution path)
    are evidence that they are one model: the same stem, or both in
    :data:`CONVENTIONAL_WEIGHT_NAMES`."""
    first, second = PurePosixPath(primary[0]), PurePosixPath(other[0])
    if first.stem == second.stem:
        return True
    return (
        first.name in CONVENTIONAL_WEIGHT_NAMES
        and second.name in CONVENTIONAL_WEIGHT_NAMES
    )


def variant_sets(
    members: Iterable[Member], configured: Callable[[Folder], bool]
) -> dict[Key, tuple[Key, ...]]:
    """Each folder's primary read model file among *members*, by key, to
    the keys of its variants in path order (the module's rule), where the
    folder's ``config.json`` is a model's (*configured*, asked only where a
    set would be recorded). Whatever the order of *members*."""
    by_folder: dict[Folder, list[Member]] = {}
    for member in anchors(members, single_model=False):  # a scan's only
        by_folder.setdefault(member.folder, []).append(member)
    found: dict[Key, tuple[Key, ...]] = {}
    for folder in sorted(by_folder):
        group = sorted(by_folder[folder], key=member_order)
        seen = Counter(m.model_format for m in group)
        primary = group[0]
        if (
            primary.model_format not in VARIANT_FORMATS
            or seen[primary.model_format] > 1  # may be a part, not a model
        ):
            continue
        variants = sorted(
            m.key
            for m in group[1:]
            if m.model_format in VARIANT_FORMATS
            and seen[m.model_format] == 1
            and named_alike(primary.key, m.key)
        )
        if variants and configured(folder):
            found[primary.key] = tuple(variants)
    return found


def _file(key: Key, fmt: AiModelFormat) -> VariantFile:
    """The :class:`~pitloom.core.model_variant.VariantFile` of the file
    *key*, whose header confirmed *fmt*."""
    return VariantFile(key[0], key[1], str(fmt))


def record_variants(
    read: Sequence[tuple[Key, AiModelMetadata]],
    variants: Mapping[Key, tuple[Key, ...]],
    formats: Mapping[Key, AiModelFormat],
) -> None:
    """Record on each entry of *read* (each by its key) the set of
    *variants* (:func:`variant_sets`) it is in, with each file's format of
    *formats*: one record, shared by the primary and its variants that gave
    an entry; nothing for a set whose primary, or every variant, gave
    none."""
    entries = dict(read)
    for primary, others in sorted(variants.items()):
        listed = [key for key in others if key in entries]
        if primary not in entries or not listed:
            continue
        record = VariantSet(
            _file(primary, formats[primary]),
            tuple(_file(key, formats[key]) for key in listed),
        )
        for key in (primary, *listed):
            entries[key].variant_set = record
