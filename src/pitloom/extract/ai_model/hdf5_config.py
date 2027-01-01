# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Parsing of a Keras model config: the ``model_config`` root attribute of a
Keras v1/v2 HDF5 model, and ``config.json`` of a Keras v3 ``.keras``
archive, which hold the same object.

The config is untrusted JSON. A part that is not what Keras writes (not
valid JSON, nested too deeply, not an object, a name that is not a string)
is one problem per config: parsing stops there, what was read before it is
kept, and :class:`ConfigProblem` names what was lost. Absent parts are not
problems.

See also: :mod:`pitloom.extract.ai_model.hdf5` and
:mod:`pitloom.extract.ai_model.keras`, which read the configs,
:mod:`pitloom.extract.ai_model._keras_config_parts` (its parts),
:mod:`pitloom.extract.ai_model.keras_training_config` (the training config),
and :mod:`pitloom.extract.ai_model._hdf5_warnings`, which says the problems.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from pitloom.core.claim import TECHNIQUE_ELEMENT_COUNT
from pitloom.core.internal_error import reraise_internal
from pitloom.core.json_encoding import parser_limit
from pitloom.core.model_keys import HYPERPARAMETER_PREFIX, INPUT_KEY, property_key
from pitloom.core.source_metadata import record_scalar_property
from pitloom.extract.ai_model._content_claims import (
    content_source,
    record_key_claims,
    record_measured_claim,
    record_model_claim,
)
from pitloom.extract.ai_model._keras_config_parts import (
    HDF5_LAYOUT,
    LAYERS_AT,
    ConfigLayout,
    ConfigShapeError,
    extract_input_from_layers,
    member_object,
    member_text,
)
from pitloom.logging_config import one_line

#: Characters of an unparsed ``model_config`` kept in
#: ``properties["model_config_raw"]``.
RAW_CONFIG_CHARS = 500
#: The property an unparsed ``model_config`` is kept in.
RAW_CONFIG_KEY = "model_config_raw"

#: The fields a model config sets, named when it cannot be read.
MODEL_CONFIG_FIELDS = (
    "type_of_model",
    "name",
    "hyperparameters",
    "inputs",
    "properties.layer_count",
)
#: The fields a training config sets, named when it cannot be read.
TRAINING_CONFIG_FIELDS = (
    "properties.optimizer",
    "properties.loss",
    "properties.metrics",
)
#: The fields each root attribute sets, named when it cannot be read.
ATTRIBUTE_FIELDS = {
    "keras_version": ("framework_version", "format_version"),
    "backend": ("properties.backend",),
    "model_config": MODEL_CONFIG_FIELDS,
    "training_config": TRAINING_CONFIG_FIELDS,
}


class ConfigProblem(NamedTuple):
    """Why an attribute could not be read whole.

    Attributes:
        part: The first part not as Keras writes it.
        error: What is wrong with it, then each later problem's own text,
            ``; ``-joined, on one line.
        lost: The fields that stay unset because of them.
    """

    part: str
    error: str
    lost: tuple[str, ...]

    @property
    def text(self) -> str:
        """The reason, as a warning says it."""
        return f"{self.part} {self.error}"

    @classmethod
    def of(
        cls, errors: Sequence[ConfigShapeError], lost: Iterable[str]
    ) -> ConfigProblem:
        """The problem of *errors*, at least one, in the order found."""
        first, *rest = errors
        error = "; ".join([one_line(first.reason), *(one_line(e) for e in rest)])
        return cls(first.part, error, tuple(lost))


def json_object(raw: str | bytes, what: str) -> dict[str, Any]:
    """The JSON object in *raw*; ``{}`` for JSON ``null`` (no data).

    *raw* as bytes is decoded as :func:`json.loads` does (UTF-8, -16 or -32,
    a UTF-8 byte order mark skipped).

    Raises:
        ConfigShapeError: *raw* is not valid JSON (bytes that are not text
            included), is over a limit of the parser, or is not an object;
            the message is the reason, as it reads after *what*.
    """
    try:
        parsed = json.loads(raw)
    # Any ValueError: a JSONDecodeError, bytes that are not UTF-8, an integer
    # over Python's digit limit; a RecursionError: nesting too deep to parse.
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        limit = parser_limit(exc)
        said = (
            f"is not valid JSON ({exc})" if limit is None else f"not parsed ({limit})"
        )
        raise ConfigShapeError(what, said) from exc
    if parsed is None:
        return {}
    if not isinstance(parsed, dict):
        raise ConfigShapeError(what, "is not a JSON object")
    return parsed


@dataclass
class _Progress:
    """What :func:`_read_model_config` reads into, has read, and has yet to.

    Attributes:
        label: The model file's name, as read.
        hyperparameters: Filled in place.
        inputs: Filled in place.
        properties: Filled in place.
        provenance: Filled in place.
        layout: Where the config sits, and how it is read.
        layers_at: The keys of the list of layers in the model config.
        natives: Filled in place with the native value of each property
            held as text, for :func:`pitloom.core.source_metadata.source_metadata`.
        problems: Each name skipped by :attr:`ConfigLayout.skip_bad_names`,
            then the part that stopped reading, if any.
        type_of_model: The model class, once read.
        name: The model name, once read.
        lost: The fields the stages not yet passed would set, so that a raise
            names them.
    """

    label: str
    hyperparameters: dict[str, Any]
    inputs: list[dict[str, Any]]
    properties: dict[str, str]
    provenance: dict[str, str]
    layout: ConfigLayout = HDF5_LAYOUT
    layers_at: tuple[str, ...] = LAYERS_AT
    natives: dict[str, Any] = field(default_factory=dict)
    problems: list[ConfigShapeError] = field(default_factory=list)
    type_of_model: str | None = None
    name: str | None = None
    lost: list[str] = field(default_factory=lambda: list(MODEL_CONFIG_FIELDS))

    def key_at(self, under: str) -> str:
        """The key path of *under*, a path under the model config."""
        return f"{self.layout.where}.{under}"

    def record(self, name: str, *keys: str) -> None:
        """Record that the field *name* is read at *keys* of the model config."""
        location = self.layout.location(*keys)
        record_model_claim(self.provenance, name, self.label, location)

    def text_at(
        self, parent: dict[str, Any], key: str, under: str
    ) -> tuple[str | None, bool]:
        """``parent[key]`` as text (:func:`member_text`), *under* naming it
        in the model config, and whether it was a value to keep.

        Raises:
            ConfigShapeError: The value is not a string, and the layout does
                not skip such a name.
        """
        try:
            return member_text(parent, key, self.key_at(under)), True
        except ConfigShapeError as exc:
            if not self.layout.skip_bad_names:
                raise
            self.problems.append(exc)
            return None, False


def _read_layers(config: dict[str, Any], done: _Progress) -> None:
    """The layer count and input shape of the layers, when present.

    Raises:
        ConfigShapeError: ``layers``, or a layer reached, is not what Keras
            writes.
    """
    layers = config.get("layers")
    if layers is not None and not isinstance(layers, list):
        raise ConfigShapeError(done.key_at("config.layers"), "is not a list")
    done.lost.remove("properties.layer_count")
    if layers is None:
        return
    record_scalar_property(done.properties, done.natives, "layer_count", len(layers))
    # Counted by Pitloom, not stated by the file.
    counted = content_source(done.label, done.layout.location(*done.layers_at))
    record_measured_claim(
        done.provenance,
        property_key("layer_count"),
        counted,
        TECHNIQUE_ELEMENT_COUNT,
    )
    done.inputs.extend(
        extract_input_from_layers(
            layers, done.label, done.provenance, done.layout, done.layers_at
        )
    )


def _read_hyperparameters(config: dict[str, Any], done: _Progress) -> None:
    """The scalar entries of ``config``, each with its claim."""
    for key, val in config.items():
        if key in done.layout.skipped_keys:
            continue
        if isinstance(val, (int, float, bool, str)):
            done.hyperparameters[key] = val
    record_key_claims(
        done.provenance,
        HYPERPARAMETER_PREFIX,
        done.hyperparameters,
        done.label,
        location=lambda key: done.layout.location("config", key),
    )
    done.lost.remove("hyperparameters")


def _read_names(model_config: dict[str, Any], done: _Progress) -> dict[str, Any]:
    """The class and the name of the model; its ``config``, for the stages
    after them. One that is a list, the layers themselves
    (:attr:`ConfigLayout.list_config`), states no name and is given as an
    object of its layers.

    Raises:
        ConfigShapeError: A name is not a string (when the layout does not
            skip it), or ``config`` is not an object.
    """
    type_of_model, kept = done.text_at(model_config, "class_name", "class_name")
    if kept:
        done.type_of_model = type_of_model
        if type_of_model:
            done.record("type_of_model", "class_name")
        done.lost.remove("type_of_model")

    layers = model_config.get("config")
    if done.layout.list_config and isinstance(layers, list):
        done.layers_at = ("config",)
        config: dict[str, Any] = {"layers": layers}
    else:
        config = member_object(model_config, "config", done.key_at("config"))
    for key in ("name", "model_name"):
        name, kept = done.text_at(config, key, f"config.{key}")
        if not kept or name:
            break
    if kept:
        done.name = name
        if name:
            done.record("name", "config", key)
        done.lost.remove("name")
    return config


def _read_built_shape(
    model_config: dict[str, Any], config: dict[str, Any], done: _Progress
) -> None:
    """The input shape the model was built with, for layers that state none:
    ``build_config.input_shape``, else ``config.build_input_shape``.

    Raises:
        ConfigShapeError: ``build_config`` is not an object.
    """
    build = member_object(model_config, "build_config", done.key_at("build_config"))
    shape, at = build.get("input_shape"), ("build_config", "input_shape")
    if shape is None:
        shape, at = config.get("build_input_shape"), ("config", "build_input_shape")
        if not isinstance(shape, (list, dict)):
            return  # a scalar is kept as a hyperparameter
    done.inputs.append({"shape": shape})
    done.record(INPUT_KEY, *at)


def _read_model_config(model_config: dict[str, Any], done: _Progress) -> None:
    """The stages of :func:`parse_model_config_object`, in the order that
    keeps the most when one raises."""
    config = _read_names(model_config, done)
    # Layers are recorded before the hyperparameters, as SBOM output has always
    # ordered them; a bad layers part must not lose the hyperparameters.
    layers_error: ConfigShapeError | None = None
    try:
        _read_layers(config, done)
    except ConfigShapeError as exc:
        layers_error = exc
    _read_hyperparameters(config, done)
    if layers_error is not None:
        raise layers_error

    if not done.inputs:
        _read_built_shape(model_config, config, done)
    done.lost.remove("inputs")


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def parse_model_config_object(
    model_config: dict[str, Any],
    label: str,
    hyperparameters: dict[str, Any],
    inputs: list[dict[str, Any]],
    properties: dict[str, str],
    provenance: dict[str, str],
    natives: dict[str, Any] | None = None,
    layout: ConfigLayout = HDF5_LAYOUT,
) -> tuple[str | None, str | None, ConfigProblem | None]:
    """Read a Keras model config, already parsed: the object of an HDF5
    ``model_config`` attribute or of a ``.keras`` archive's ``config.json``,
    where *layout* says it sits.

    Extracts:

    - ``class_name`` -> ``type_of_model`` (returned)
    - ``config.name`` (else ``config.model_name``) -> ``name`` (returned)
    - Scalar entries of ``config`` but the layout's skipped keys
      -> *hyperparameters*
    - The number of ``config.layers`` (of the entries of ``config``, when it
      is the list Keras 1 writes) -> ``properties["layer_count"]``
    - The input shape a layer states
      (:func:`~pitloom.extract.ai_model._keras_config_parts.extract_input_from_layers`),
      else the top-level ``build_config.input_shape``, else
      ``config.build_input_shape`` (Keras 2, a ``Sequential`` built after it
      was made) -> *inputs*
    - Per-field claims, as claim entries -> *provenance*

    *hyperparameters*, *inputs*, *properties* and *provenance* are filled in
    place; *natives*, when given, with the native value of each property
    held as text (``layer_count``), for
    :func:`pitloom.core.source_metadata.source_metadata`.

    Returns:
        ``(type_of_model, name, problem)``. *problem* is ``None``, or why the
        config could not be read whole (a part of it not an object or a
        string); what was read before it is kept.
    """
    done = _Progress(
        label, hyperparameters, inputs, properties, provenance, layout=layout
    )
    if natives is not None:
        done.natives = natives
    try:
        _read_model_config(model_config, done)
    except ConfigShapeError as exc:
        done.problems.append(exc)
    problem = ConfigProblem.of(done.problems, done.lost) if done.problems else None
    return done.type_of_model, done.name, problem


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def parse_model_config(
    raw: str,
    label: str,
    hyperparameters: dict[str, Any],
    inputs: list[dict[str, Any]],
    properties: dict[str, str],
    provenance: dict[str, str],
    natives: dict[str, Any] | None = None,
) -> tuple[str | None, str | None, ConfigProblem | None]:
    """Parse ``model_config`` JSON from a Keras v1/v2 HDF5 model, as
    :func:`parse_model_config_object` reads it.

    Returns:
        ``(type_of_model, name, problem)``. *problem* is ``None``, or why the
        config could not be read whole (not JSON, not an object, a part of
        it not an object or a string); what was read before it is kept.
    """
    try:
        model_config = json_object(raw, "model_config")
    except ConfigShapeError as exc:
        return None, None, ConfigProblem.of([exc], MODEL_CONFIG_FIELDS)
    return parse_model_config_object(
        model_config, label, hyperparameters, inputs, properties, provenance, natives
    )
