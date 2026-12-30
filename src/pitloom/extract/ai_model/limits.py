# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Bounds every AI model reader answers to, and what a reader raises when a
file exceeds one.

A model file is untrusted: what it declares (an entry count, an array
length, a header size) decides how much a parser allocates or loops. A
reader checks the declaration first and raises :class:`ModelOverCap`
(:class:`ModelLimitExceeded` for a declaration the file cannot hold); the
scanner reports it once and keeps a format-only entry.

See also: :mod:`pitloom.extract.scanner` (reports the exceptions) and
:mod:`pitloom.extract.ai_model.archive_member` (bounded archive reads).
"""

from __future__ import annotations

import contextlib
import contextvars
import logging
from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace
from itertools import islice

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.model_keys import (
    HYPERPARAMETER_PREFIX,
    INPUT_KEY,
    OUTPUT_KEY,
    PROPERTY_PREFIX,
)
from pitloom.core.model_name_cap import (
    MODEL_NAME_CAP,
)
from pitloom.core.model_originators import ORIGINATORS_PROVENANCE_KEY
from pitloom.core.run_settings import (
    SETTING_READER_FIELD_LIMIT,
    SETTING_READER_MODEL_LIMIT,
    setting_reason,
)
from pitloom.core.source_metadata import MAX_MODEL_ENTRIES, MODEL_ENTRIES_CAP, model_cap
from pitloom.core.untrusted_text import escape_lone_surrogates_in
from pitloom.extract.ai_model._content_claims import mark_cut
from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.unrecordable import notice_unrecordable
from pitloom.logging_config import loggable
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.text import warn_lone_surrogates

__all__ = [
    "MAX_MODEL_ENTRIES",
    "ModelLimitExceeded",
    "ModelOverCap",
    "ScanBudgetExceeded",
    "cap_and_warn",
    "cap_entries",
    "field_cap",
    "charge_read",
    "charging_reads",
    "recordable_labels",
    "settle_read_text",
    "warn_name_cut",
]

log = logging.getLogger(__name__)


class ModelLimitExceeded(Exception):
    """A model file declares or holds more than a reader will process.

    Not a :class:`ValueError`: a reader's ``except Exception`` fallback must
    let it through (``except ModelLimitExceeded: raise`` first), so the
    scanner reports it once instead of each reader degrading quietly.

    Attributes:
        reason: What was exceeded, as one short phrase (no path).
        fault: The reason of the file's source outcome, a word of
            :data:`pitloom.core.claim.REASONS` its raise site names;
            ``None`` when the read records none.
        tool: The library the fault is of (``tool-incompatible``).
    """

    def __init__(
        self, reason: str, *, fault: str | None, tool: str | None = None
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.fault = fault
        self.tool = tool


class ModelOverCap(ModelLimitExceeded):
    """A model file, or a member of its archive, over *cap*; the scanner
    says so through :func:`~pitloom.messages.files.warn_over_cap`.

    Attributes:
        cap: The cap exceeded, under the setting of the run record that
            stands for it: its own, else ``reader_model_limit`` (a
            reader's fixed limit on the whole model).
        member: The archive member over it, ``None`` for the file itself.
    """

    def __init__(self, cap: Cap, member: str | None = None) -> None:
        if cap.setting is None:
            cap = replace(cap, setting=SETTING_READER_MODEL_LIMIT)
        super().__init__(cap.reason, fault=setting_reason(str(cap.setting)))
        self.cap = cap
        self.member = member


class ScanBudgetExceeded(ModelLimitExceeded):
    """A producer's overall extraction budget is spent. The producer has
    already logged the one warning for it; the scanner keeps a format-only
    entry, quietly, and no source outcome."""

    def __init__(self) -> None:
        super().__init__("scan budget spent", fault=None)


# Called with every byte count an archive-member read returns; raises
# ScanBudgetExceeded when the producer's budget is spent.
_charge: contextvars.ContextVar[Callable[[int], None] | None] = contextvars.ContextVar(
    "pitloom_model_read_charge", default=None
)


@contextlib.contextmanager
def charging_reads(charge: Callable[[int], None]) -> Iterator[None]:
    """Count, through *charge*, the bytes every bounded archive-member read
    in the block returns (see :func:`charge_read`)."""
    token = _charge.set(charge)
    try:
        yield
    finally:
        _charge.reset(token)


def charge_read(size: int) -> None:
    """Report *size* bytes read to the active :func:`charging_reads`, if any."""
    charge = _charge.get()
    if charge is not None:
        charge(size)


def cap_entries(meta: AiModelMetadata) -> list[str]:
    """Keep the first :data:`MAX_MODEL_ENTRIES` entries of each list
    (``inputs``, ``outputs``, ``originators``), map (``hyperparameters``,
    ``properties``, ``raw_metadata``) and list kept as one hyperparameter
    (its claim marked cut) of *meta*, and drop the provenance and
    the ``raw_metadata_types`` of the dropped keys; add the number of
    ``raw_metadata`` keys dropped to ``raw_metadata_dropped``. Returns the
    sorted names of the fields cut.

    "First" is the order a reader hands over: file order, which is the same
    on every run; a reader whose source has none (Safetensors
    ``__metadata__``) sorts by key before the cut.

    A capped map is rebuilt, not trimmed: a dict never gives back the table
    it grew to, so deleting keys would keep a huge model's memory.
    """
    cut: list[str] = []
    for name in ("inputs", "outputs", "originators"):
        items = getattr(meta, name)
        if len(items) > MAX_MODEL_ENTRIES:
            del items[MAX_MODEL_ENTRIES:]  # a list does shrink
            cut.append(name)
    # Only the kept keys are collected: a set of the dropped ones would cost
    # as much as the map being cut.
    kept: dict[str, dict[str, object]] = {}
    for name in ("hyperparameters", "properties", "raw_metadata"):
        mapping = getattr(meta, name)
        if len(mapping) > MAX_MODEL_ENTRIES:
            if name == "raw_metadata":
                meta.raw_metadata_dropped += len(mapping) - MAX_MODEL_ENTRIES
            kept[name] = dict(islice(mapping.items(), MAX_MODEL_ENTRIES))
            setattr(meta, name, kept[name])
            cut.append(name)
    if "raw_metadata" in kept:
        types = meta.raw_metadata_types
        meta.raw_metadata_types = {
            key: types[key] for key in kept["raw_metadata"] if key in types
        }
    if kept:
        meta.provenance = {
            key: value
            for key, value in meta.provenance.items()
            if _provenance_kept(key, kept)
        }
    if _cut_listed_hyperparameters(meta) and "hyperparameters" not in cut:
        cut.append("hyperparameters")
    return sorted(cut)


def _cut_listed_hyperparameters(meta: AiModelMetadata) -> bool:
    """Keep the first :data:`MAX_MODEL_ENTRIES` items of each hyperparameter
    of *meta* that is a list, its claim marked cut; whether any was cut. The
    list itself is not touched: models of one folder can share it."""
    cut = False
    for key, value in meta.hyperparameters.items():
        if isinstance(value, list) and len(value) > MAX_MODEL_ENTRIES:
            meta.hyperparameters[key] = value[:MAX_MODEL_ENTRIES]
            mark_cut(meta.provenance, f"{HYPERPARAMETER_PREFIX}.{key}")
            cut = True
    return cut


def field_cap(cap: Cap, fmt: str) -> Cap:
    """*cap*, a reader's fixed limit on one field or part of a model file,
    naming the model (:func:`~pitloom.core.source_metadata.model_cap`) under
    the setting that stands for it, ``reader_field_limit``; a cap of a
    setting of its own keeps it."""
    if cap.setting is None:
        cap = replace(cap, setting=SETTING_READER_FIELD_LIMIT)
    return model_cap(cap, fmt)


def cap_and_warn(meta: AiModelMetadata, fmt: AiModelFormat, where: str) -> list[Cap]:
    """Apply :func:`cap_entries` to *meta* and say so once, naming *where*
    (the model's loggable path); returns the limits reached, for the
    file's source outcome ``partial``. A list that keeps its claim
    (``inputs``, ``outputs``, ``originators``) is marked cut on it. Called
    once per local model, after the files beside it are read, on every
    surface: for a model whose file was read, and for one whose entry
    holds only what those files state. A Hugging Face model
    (``read_huggingface``) is not cut.
    Then :func:`settle_read_text`, so the text is walked once cut."""
    cut = cap_entries(meta)
    reached = settle_read_text(meta, fmt, where, of_file=True)
    if cut:
        cap = field_cap(MODEL_ENTRIES_CAP, fmt)
        for name in cut:
            if name in _LIST_FIELDS:
                mark_cut(meta.provenance, _LIST_FIELDS[name])
        outcome = f"the first {MAX_MODEL_ENTRIES} kept in {', '.join(cut)}"
        warn_over_cap(log, cap, where, outcome)
        reached.append(cap)
    return reached


#: What a model whose labels are not recorded keeps: its label count.
NO_LABEL = "no label recorded"


def recordable_labels(
    labels: Sequence[str], limits: Limits, where: str
) -> tuple[str, ...]:
    """*labels*, or none of them when one is longer than
    ``limits.max_label_bytes`` in UTF-8, with one warning naming *where*
    (the model file). A label is untrusted text of any length; the caller
    still records the label count it read."""
    cap = Cap(limits.max_label_bytes, "byte", "label")
    for label in labels:
        if len(label.encode("utf-8", "surrogatepass")) > cap.limit:
            warn_over_cap(log, cap, where, NO_LABEL)
            return ()
    return tuple(labels)


def settle_read_text(
    meta: AiModelMetadata,
    fmt: str,
    where: str,
    *,
    of_file: bool = False,
    lone: bool = False,
) -> list[Cap]:
    """The text rules for a model as read, each said once naming *where*:
    every lone surrogate, which no UTF-8 output can hold, written as text
    (:func:`~pitloom.core.untrusted_text.escape_lone_surrogates_in`), then
    :func:`warn_name_cut`, then the G7 honesty notice
    (:func:`~pitloom.extract.ai_model.unrecordable.notice_unrecordable`).
    Called once per model, before anything is derived from its text (an
    id, a name): by :func:`cap_and_warn` for a local model, and by
    ``read_huggingface`` for a Hugging Face model. A model file's path is
    kept as read for its later warnings first
    (:attr:`~pitloom.core.ai_metadata.AiModelFormatInfo.logged_path`).
    Returns the limits reached; *of_file*: as :func:`warn_name_cut`; *lone*:
    a text of *meta* had a lone surrogate, escaped before."""
    shown = meta.format_info.shown_path
    if shown is not None:
        meta.format_info.logged_path = loggable(shown)
    if escape_lone_surrogates_in(meta)[1] or lone:
        warn_lone_surrogates(log, file=where, model_format=fmt)
    reached = warn_name_cut(meta, fmt, where, of_file=of_file)
    notice_unrecordable(meta, fmt, where)
    return reached


def warn_name_cut(
    meta: AiModelMetadata, fmt: str, where: str, *, of_file: bool = False
) -> list[Cap]:
    """Say once, naming *where*, that the name *meta* shows was cut to
    :data:`~pitloom.core.model_name_cap.MODEL_NAME_CAP` code points
    (:meth:`~pitloom.core.ai_metadata.AiModelMetadata.resolve_name`); quiet
    when it was not. Called once per model, by :func:`settle_read_text`.
    Returns the limit when reached, else nothing. *of_file*: the model is
    a file, whose source outcome records the limit, so the line names its
    setting (``reader_field_limit``); a Hugging Face model's does not, and
    no outcome is recorded for it."""
    if meta.name_cut_length() is None:
        return []
    cap = model_cap(MODEL_NAME_CAP, fmt)
    if of_file:
        cap = field_cap(cap, fmt)
    warn_over_cap(log, cap, where, "model name cut")
    return [cap]


#: A list :func:`cap_entries` cuts -> the provenance key of its claim.
_LIST_FIELDS = {
    "inputs": INPUT_KEY,
    "outputs": OUTPUT_KEY,
    "originators": ORIGINATORS_PROVENANCE_KEY,
}

#: A provenance key's prefix -> the field of
#: :class:`~pitloom.core.ai_metadata.AiModelMetadata` its entries are of;
#: any other prefix is the field's own name (a route that writes it so).
_FIELD_OF_PREFIX = {
    PROPERTY_PREFIX: "properties",
    HYPERPARAMETER_PREFIX: "hyperparameters",
}


def _provenance_kept(key: str, kept: dict[str, dict[str, object]]) -> bool:
    """Whether provenance *key* (``"<prefix>.<entry>"`` or a plain field)
    survives the cut recorded in *kept*."""
    prefix, dot, entry = key.partition(".")
    field = _FIELD_OF_PREFIX.get(prefix, prefix)
    return not dot or field not in kept or entry in kept[field]
