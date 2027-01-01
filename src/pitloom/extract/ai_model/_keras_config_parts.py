# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The parts of a Keras config: where a model config sits in its file, the
checked access to a part, and the input shape its layers state.

See also: :mod:`pitloom.extract.ai_model.hdf5_config`, which reads the whole
model config with them.
"""

from __future__ import annotations

from typing import Any, NamedTuple

from pitloom.core.model_keys import INPUT_KEY
from pitloom.extract.ai_model._content_claims import (
    pointer_location,
    record_model_claim,
)

#: Where the layers of a model config are: ``config.layers``.
LAYERS_AT = ("config", "layers")


class ConfigShapeError(ValueError):
    """A config *part* (``model_config.config``) that is not what Keras
    writes, and what is wrong with it, *reason*; its text is both."""

    def __init__(self, part: str, reason: str) -> None:
        super().__init__(f"{part} {reason}")
        #: The key path of the part.
        self.part: str = part
        #: What is wrong with it (``is not an object``).
        self.reason: str = reason

    def __reduce__(self) -> tuple[type[ConfigShapeError], tuple[str, str]]:
        return (type(self), (self.part, self.reason))


def _object(value: Any, what: str) -> dict[str, Any]:
    """*value* as a mapping.

    Raises:
        ConfigShapeError: *value* is not an object (``null`` included).
    """
    if not isinstance(value, dict):
        raise ConfigShapeError(what, "is not an object")
    return value


def member_object(parent: dict[str, Any], key: str, what: str) -> dict[str, Any]:
    """``parent[key]`` as a mapping; ``{}`` when absent or ``null``.

    Raises:
        ConfigShapeError: The value is something else than an object.
    """
    value = parent.get(key)
    return {} if value is None else _object(value, what)


def member_text(parent: dict[str, Any], key: str, what: str) -> str | None:
    """``parent[key]`` as text; ``None`` when absent, ``null`` or empty.

    Raises:
        ConfigShapeError: The value is something else than a string.
    """
    value = parent.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ConfigShapeError(what, "is not a string")
    return value or None


class ConfigLayout(NamedTuple):
    """Where a model config sits in its file, and how its reader treats it.

    Attributes:
        where: The key path of the model config, as claim entries and a
            problem name it (``model_config`` in HDF5, ``config`` in
            ``.keras``).
        skipped_keys: The keys of its ``config`` that are no hyperparameters.
        skip_bad_names: Whether a class or model name that is not a string is
            skipped, reading going on; else reading stops there (HDF5 then
            keeps the raw text in its place).
        part: The part of the file that holds the config's JSON, as a claim's
            location names it: the root attribute ``/@model_config`` in
            HDF5, the member ``config.json`` in ``.keras``.
        list_config: Whether ``config`` may be the list of the layers itself,
            as ``Sequential.get_config`` of Keras 1 writes it (HDF5 only).
    """

    where: str = "model_config"
    skipped_keys: tuple[str, ...] = ("name", "layers")
    skip_bad_names: bool = False
    part: str = "/@model_config"
    list_config: bool = True

    def location(self, *keys: str) -> str:
        """Where the value at *keys* of the config is: the part, ``#`` and a
        JSON Pointer (``/@model_config#/config/name``)."""
        return pointer_location(self.part, *keys)


#: The layout of the ``model_config`` root attribute of an HDF5 model.
HDF5_LAYOUT = ConfigLayout()


def _layer_input_shape(
    layer: dict[str, Any], where: str
) -> tuple[Any, str, str] | None:
    """The input shape *layer*, at *where*, states, its part and its key.

    Keras 1 and 2 write ``batch_input_shape`` on an ``InputLayer`` and on any
    other layer given one. It comes first: Keras 3 loads such a file by setting
    its own ``batch_shape`` to it. A nested model of Keras 1 has a list as
    ``config``, which states none.
    """
    is_input = layer.get("class_name", "") == "InputLayer"
    last = ("config", "batch_shape") if is_input else ("build_config", "input_shape")
    first = ("config", "batch_input_shape")
    has_first = is_input or isinstance(layer.get("config"), dict)
    for part, key in (first, last) if has_first else (last,):
        shape = member_object(layer, part, f"{where}.{part}").get(key)
        if shape is not None:
            return shape, part, key
    return None


def extract_input_from_layers(
    layers: list[Any],
    label: str,
    provenance: dict[str, str],
    layout: ConfigLayout = HDF5_LAYOUT,
    at: tuple[str, ...] = LAYERS_AT,
) -> list[dict[str, Any]]:
    """Extract the model input shape from the list of layers of a Keras config.

    Tries each layer in order: its ``config.batch_input_shape`` (Keras 1 and
    2), else an ``InputLayer``'s ``config.batch_shape`` (Keras 3) or another
    layer's ``build_config.input_shape`` (:func:`_layer_input_shape`).

    Args:
        layers: The list of layers of the model config.
        label: The model file's name, as read.
        provenance: Updated in place with the claim of ``inputs``.
        layout: Where the model config sits.
        at: The keys of *layers* in the model config.

    Returns:
        A list of the one shape found, or of none.

    Raises:
        ConfigShapeError: A layer, or its ``config`` or ``build_config``,
            reached before a shape is found is not an object.
    """
    for i, entry in enumerate(layers):
        where = f"{at[-1]}[{i}]"
        found = _layer_input_shape(_object(entry, where), where)
        if found is not None:
            shape, part, key = found
            location = layout.location(*at, str(i), part, key)
            record_model_claim(provenance, INPUT_KEY, label, location)
            return [{"shape": shape}]
    return []
