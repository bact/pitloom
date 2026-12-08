# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""fastText model metadata extractor."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from pitloom.core.ai_metadata import (
    MAX_MODEL_ENTRIES,
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    source_metadata,
)
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import TECHNIQUE_CODE_LOOKUP
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import LegacyForm, record_legacy_claim
from pitloom.core.quote_source import quote_source
from pitloom.extract.ai_model._content_claims import (
    TECHNIQUE_FORMAT_IMPLIED,
    content_source,
    inferred_claim,
    measured_claim,
    record_key_claims,
    record_model_claim,
)
from pitloom.extract.ai_model.formats import FormatError, LimitExceeded, Limits
from pitloom.extract.ai_model.formats.fasttext_layout import (
    MAXN_RESET_VERSION,
    check_fasttext_layout,
)
from pitloom.extract.ai_model.limits import NO_LABEL, ModelOverCap, recordable_labels
from pitloom.extract.ai_model.reader_requirements import missing_library
from pitloom.logging_config import loggable, one_line
from pitloom.messages import emit
from pitloom.messages.files import (
    Cap,
    warn_over_cap,
)
from pitloom.messages.model_fields import (
    FASTTEXT_ARGS_LINE,
    FASTTEXT_LABELS_LINE,
    FASTTEXT_QUANT_LINE,
    MODEL_FIELD_UNREADABLE,
)

log = logging.getLogger(__name__)

_LIMITS = Limits()
#: Most labels recorded, as CRFsuite's label count: a model with more keeps
#: its label count (``outputs``) and records no label.
_LABELS_CAP = Cap(MAX_MODEL_ENTRIES, "label", "label-count")
#: Most work the native loader may do computing a dictionary's character
#: n-grams, as the layout check bounds it: a model over it is not loaded.
MAX_FASTTEXT_SUBWORD_UNITS = _LIMITS.max_fasttext_subword_units

# Maps Args attribute names (from model.f.getArgs()) to hyperparameter keys.
# The Python fasttext package exposes training configuration via the C++
# binding at model.f.getArgs(), not via individual get_*() methods on the
# model object.  model.get_dimension() is the only training param available
# directly on the model; it mirrors args.dim.  `lr` and `minCountLabel` are
# not in the .bin file: after loading, getArgs() holds their defaults (0.05,
# 0), not the training values, so they are not read.
_FASTTEXT_ARGS_HYPERPARAMS: tuple[tuple[str, str], ...] = (
    ("dim", "dim"),
    ("epoch", "epoch"),
    ("wordNgrams", "wordNgrams"),
    ("minCount", "minCount"),
    ("minn", "minn"),
    ("maxn", "maxn"),
    ("neg", "neg"),
    ("bucket", "bucket"),
    ("ws", "ws"),
)


#: fastText's only quantiser (``FastText::quantize``): a quantised model's
#: input matrix, and with ``args.qout`` its output matrix, are product-quantised.
_FASTTEXT_QUANTIZATION = "product quantization"
#: Why a load the binding refused for its bytes name failed, said instead of
#: the binding's own text.
_NAME_REFUSED = "the fastText binding cannot open this file name"


def _check_layout(model_path: Path) -> int:
    """The file's format version, once the file is known to be one the
    native loader can load safely: whole (the loader never checks, and on a
    truncated file reports uninitialised values or reads without end),
    holding no value that crashes or hangs it, and its dictionary's
    character n-grams within :data:`MAX_FASTTEXT_SUBWORD_UNITS`.

    Raises:
        pitloom.extract.ai_model.limits.ModelOverCap: The n-grams are over
            :data:`MAX_FASTTEXT_SUBWORD_UNITS`.
        ValueError: The file is not such a model, or cannot be read.
    """
    try:
        with model_path.open("rb") as handle:
            return check_fasttext_layout(handle, _LIMITS)
    except LimitExceeded:
        raise ModelOverCap(
            Cap(MAX_FASTTEXT_SUBWORD_UNITS, "unit", "fastText-subword")
        ) from None
    except FormatError as exc:
        raise ValueError(f"not a readable fastText model: {exc.reason}") from exc
    except OSError as exc:
        raise ValueError(
            f"Failed to read fastText file {quote_source(model_path)}: {exc}"
        ) from exc


def _binding_name(model_path: Path) -> str | bytes:
    """*model_path* as the binding takes it: a str, which it encodes as
    UTF-8; the file system's bytes for a name that is not UTF-8
    (a byte 0xFF in it, on POSIX), which a str cannot carry."""
    name = str(model_path)
    try:
        name.encode("utf-8")
    except UnicodeEncodeError:
        return os.fsencode(model_path)
    return name


def _load_fasttext_model(model_path: Path) -> tuple[Any, int]:
    """Load a fastText model with consistent dependency and format errors;
    the model and its file version."""
    try:
        # pylint: disable-next=import-outside-toplevel
        import fasttext
    except Exception as exc:  # a broken install raises more than ImportError
        reraise_internal(exc)
        raise missing_library(AiModelFormat.FASTTEXT, exc) from exc

    version = _check_layout(model_path)
    name = _binding_name(model_path)
    try:
        return fasttext.load_model(name), version
    except Exception as exc:
        reraise_internal(exc)
        failure = exc
        if isinstance(exc, TypeError) and isinstance(name, bytes):
            # The binding's argument mismatch: its text holds a memory address.
            failure = ValueError(_NAME_REFUSED)
        log.debug(
            "Failed to load fastText model from %s: %s",
            loggable(str(model_path)),
            loggable(str(failure)),
        )
        raise ValueError(
            f"Failed to load fastText model from {quote_source(model_path)}: {failure}"
        ) from exc


def _read_fasttext_quantised(model: Any) -> bool:
    """Whether the model is quantised: the ``quant_input`` flag the file
    stores before its input matrix (``False`` when it cannot be read)."""
    try:
        return bool(model.f.isQuant())
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        emit(
            log,
            MODEL_FIELD_UNREADABLE,
            logging.WARNING,
            line=FASTTEXT_QUANT_LINE,
            error=one_line(exc),
            fields=("quantization", "hyperparameters.qout"),
        )
        return False


def _extract_fasttext_args(
    model: Any,
    quantised: bool,
) -> tuple[dict[str, Any], dict[str, str], str | None]:
    """Read optional training arguments exposed by the fastText binding;
    ``qout`` (the output matrix quantised) only from a *quantised* model."""
    hyperparameters: dict[str, Any] = {}
    properties: dict[str, str] = {}
    type_of_model: str | None = None

    try:
        args = model.f.getArgs()
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        emit(
            log,
            MODEL_FIELD_UNREADABLE,
            logging.WARNING,
            line=FASTTEXT_ARGS_LINE,
            error=one_line(exc),
            fields=(
                "hyperparameters",
                "properties.lossName",
                "type_of_model",
                "properties.labels",
                "outputs",
            ),
        )
        return hyperparameters, properties, type_of_model

    for attr, param_key in _FASTTEXT_ARGS_HYPERPARAMS:
        value = getattr(args, attr, None)
        if value is not None:
            hyperparameters[param_key] = value
    qout = getattr(args, "qout", None) if quantised else None
    if qout is not None:
        hyperparameters["qout"] = qout

    model_enum = getattr(args, "model", None)
    type_of_model = getattr(model_enum, "name", None) or None

    loss_enum = getattr(args, "loss", None)
    loss_name: str | None = getattr(loss_enum, "name", None) or None
    if loss_name:
        properties["lossName"] = loss_name

    return hyperparameters, properties, type_of_model


def _extract_fasttext_labels(model: Any) -> list[str]:
    """Read supervised labels when available."""
    get_labels = getattr(model, "get_labels", None)
    if get_labels is None:
        return []

    try:
        labels = get_labels()
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        emit(
            log,
            MODEL_FIELD_UNREADABLE,
            logging.WARNING,
            line=FASTTEXT_LABELS_LINE,
            error=one_line(exc),
            fields=("properties.labels", "outputs"),
        )
        return []
    return list(labels or ())


def _record_looked_up(
    provenance: dict[str, str], field: str, label: str, location: str
) -> None:
    """Record that *field* is the word for a code the file *label* stores
    at *location* (``args/model``): looked up, not read as written. Today's
    entry names the place with a dot."""
    claim = measured_claim(
        field, content_source(label, location), TECHNIQUE_CODE_LOOKUP
    )
    form = LegacyForm(field=location.replace("/", "."))
    record_legacy_claim(provenance, claim, form)


def read_fasttext(model_path: Path) -> AiModelMetadata:
    """Extract metadata from a fastText binary model file.

    Requires the ``fasttext`` module (``pip install fasttext-community``).

    fastText binary models (``.bin``) and quantised models (``.ftz``) store
    their training configuration in an Args struct accessible via the C++
    binding at ``model.f.getArgs()``.  This extractor reads all available
    training hyperparameters and maps them to the SPDX 3 AI profile
    ``hyperparameter`` field.  The model type (``skipgram``, ``cbow``, or
    ``supervised``) is mapped to ``type_of_model``.  Labels, ``outputs``
    and the ``text classification`` domain are read for a ``supervised``
    model only: an unsupervised model's ``get_labels()`` is its word
    vocabulary.  A supervised model with more than ``MAX_MODEL_ENTRIES``
    labels records none (one ``over-cap`` warning) and keeps its label count
    in ``outputs``.

    Extracted hyperparameters: dim, epoch, wordNgrams, minCount, minn, maxn,
    neg, bucket, ws (window size), and ``qout`` from a quantised model, whose
    ``quantization`` is ``product quantization`` (the ``quant_input`` flag,
    not the file suffix: a ``.bin`` can be quantised).  ``lr`` and
    ``minCountLabel`` are not stored in the file, so they are not read;
    ``maxn`` is not read from a supervised model of file version 11 (the
    loader resets it).

    Before the native loader runs, the file is walked in Python
    (:func:`~pitloom.extract.ai_model.formats.fasttext_layout.check_fasttext_layout`):
    one that does not hold every byte its header declares, or holds a value
    the loader cannot load safely (one that crashes or hangs it), is
    refused, as the loader checks neither; so is one whose dictionary's
    character n-grams would cost the loader more than
    :data:`MAX_FASTTEXT_SUBWORD_UNITS` units.

    Args:
        model_path: Path to a ``.bin`` or ``.ftz`` fastText model file.

    Returns:
        AiModelMetadata with available fields populated.

    Raises:
        ImportError: If ``fasttext`` is not installed.
        pitloom.extract.ai_model.limits.ModelOverCap: The dictionary's
            n-grams are over :data:`MAX_FASTTEXT_SUBWORD_UNITS`.
        ValueError: If the file is not a fastText model the loader can
            load safely, or cannot be loaded as one.
    """
    model, version = _load_fasttext_model(model_path)

    label = model_path.name
    provenance: dict[str, str] = {}
    quantised = _read_fasttext_quantised(model)
    hyperparameters, args_properties, type_of_model = _extract_fasttext_args(
        model, quantised
    )
    if version == MAXN_RESET_VERSION and type_of_model == "supervised":
        hyperparameters.pop("maxn", None)
    # Only a supervised model is a classifier with labels: on a cbow or
    # skipgram model get_labels() returns the word vocabulary (training
    # text), so it is never called there.
    supervised = type_of_model == "supervised"
    read_labels = _extract_fasttext_labels(model) if supervised else []
    # fastText is a text library; a supervised model classifies text.
    domain = ["natural language processing"]
    if supervised:
        domain.insert(0, "text classification")
    labels: list[str] = []
    if len(read_labels) > _LABELS_CAP.limit:
        warn_over_cap(log, _LABELS_CAP, str(model_path), NO_LABEL)
    else:
        labels = list(recordable_labels(read_labels, _LIMITS, str(model_path)))
    properties: dict[str, str] = {}
    collections: dict[str, list[str]] = {}
    outputs: list[dict[str, Any]] = []
    if labels:
        properties["labels"] = canonical_json(labels)
        collections["labels"] = labels
    if read_labels:
        outputs = [{"name": "label_probabilities", "shape": [len(read_labels)]}]
    properties.update(args_properties)

    # Exact per-key provenance: each hyperparameter maps to its own fastText
    # ``args.<name>`` (the dict key is the arg name here).
    record_key_claims(
        provenance,
        "hyperparameters",
        hyperparameters,
        label,
        location=lambda key: f"args/{key}",
        text=lambda key: f"args.{key}",
    )
    quantization = _FASTTEXT_QUANTIZATION if quantised else None
    if quantization:
        # A word for the stored flag, as ``type_of_model`` is for args.model;
        # not a generated method, since it is one hyperparameter entry, not a
        # property a fragment may replace.
        _record_looked_up(provenance, "quantization", label, "quant_input")
    if type_of_model:
        _record_looked_up(provenance, "type_of_model", label, "args/model")
    # Not stated in the file: derived from the format and the model kind.
    record_legacy_claim(
        provenance,
        inferred_claim(
            "domain", content_source(label, "args/model"), TECHNIQUE_FORMAT_IMPLIED
        ),
        LegacyForm(field="args.model", method="derived_from_format"),
    )

    # Per-property exact provenance (distinct origins: args.loss vs the model's
    # own label list), rather than one shared note.
    if "lossName" in properties:
        _record_looked_up(provenance, "properties.lossName", label, "args/loss")
    if "labels" in properties:
        record_model_claim(
            provenance, "properties.labels", label, "dictionary", "labels"
        )

    if outputs:
        record_legacy_claim(
            provenance,
            inferred_claim(
                "outputs", content_source(label, "dictionary"), TECHNIQUE_FORMAT_IMPLIED
            ),
            LegacyForm(
                field="labels (supervised class count)", method="derived_from_format"
            ),
        )
    return AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name=model_path.name,
            model_format=AiModelFormat.FASTTEXT,
            framework="fasttext",
        ),
        domain=domain,
        type_of_model=type_of_model,
        quantization=quantization,
        hyperparameters=hyperparameters,
        properties=properties,
        **source_metadata(properties, collections),
        outputs=outputs,
        provenance=provenance,
    )
