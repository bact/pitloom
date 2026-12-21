# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What :func:`~pitloom.extract.ai_model.formats.tflite.read_tflite` returns:
plain values, each field as the file stores it.

See also: :mod:`pitloom.extract.ai_model.formats.tflite` (the reader, which
re-exports these).
"""

from __future__ import annotations

from typing import NamedTuple

from ._errors import Malformed
from .tflite_tables import BUILTIN_OPERATORS


class TfliteTensor(NamedTuple):
    """A subgraph input or output.

    Attributes:
        tensor_index: Its index in the subgraph's tensors.
        name: Its name, ``None`` when the file has none.
        dtype: Its ``TensorType`` number, as stored (``FLOAT32`` 0 when
            left out); see :data:`~.tflite_tables.TENSOR_TYPES`.
        shape: Its ``shape``.
        shape_signature: Its ``shape_signature`` (-1 for a dimension known
            only at run time), ``None`` when the file has none.
    """

    tensor_index: int
    name: str | None
    dtype: int
    shape: tuple[int, ...]
    shape_signature: tuple[int, ...] | None


class TfliteSubgraph(NamedTuple):
    """One subgraph: its name and counts."""

    name: str | None
    tensor_count: int
    operator_count: int


class TfliteOperatorCode(NamedTuple):
    """One operator code, its fields as stored (absent: the defaults)."""

    deprecated_builtin_code: int
    builtin_code: int
    custom_code: str | None
    version: int

    @property
    def builtin(self) -> int:
        """The built-in operator: the greater of the two fields, as the
        runtime takes it (``schema_utils.cc`` ``GetBuiltinCode``)."""
        return max(self.builtin_code, self.deprecated_builtin_code)

    @property
    def builtin_name(self) -> str | None:
        """:attr:`builtin` named by the schema, ``None`` for a number it
        does not know."""
        code = self.builtin
        return BUILTIN_OPERATORS[code] if 0 <= code < len(BUILTIN_OPERATORS) else None


class TfliteSignature(NamedTuple):
    """One signature definition: its key, subgraph and the names of its
    inputs and outputs (``None`` for one the file leaves unnamed)."""

    key: str | None
    subgraph_index: int
    inputs: tuple[str | None, ...]
    outputs: tuple[str | None, ...]


class TfliteModelMetadata(NamedTuple):
    """The fields read of the TFLite Model Metadata, ``None`` when absent."""

    name: str | None
    description: str | None
    version: str | None
    author: str | None
    license: str | None
    min_parser_version: str | None


class TfliteWeight(NamedTuple):
    """One stored weight buffer, counted once.

    Attributes:
        buffer: Its index in ``buffers``, or in ``external_buffers`` when
            *external*.
        elements: The element count of the shape of the first tensor using
            it (the product of its dimensions; ``()``, a scalar: 1); when a
            dimension of that shape is negative, no count but the first
            such dimension, which a caller rejects as it would the shape.
        external: Whether its data is in a file outside the model.
    """

    buffer: int
    elements: int
    external: bool = False


class TfliteModel(NamedTuple):
    """What a TensorFlow Lite model file says about itself.

    Attributes:
        version: The schema version (3).
        description: ``Model.description``, as written (a converter writes
            its own note, ``MLIR Converted.``: the caller decides).
        subgraphs: Every subgraph, in file order.
        inputs: The first subgraph's (the main model's) inputs, at most
            the reader's ``listed`` of them, in file order.
        outputs: Its outputs, the same way.
        operator_codes: Every operator code, in file order.
        buffer_count: The length of ``buffers``.
        tensor_count: The tensors of every subgraph together.
        tensor_types: ``(TensorType number, tensor count)`` over every
            tensor, by number.
        weights: The stored weight buffers, each once (the module's rule);
            ``None`` when there are more than
            :attr:`~pitloom.extract.ai_model.formats.Limits.max_tflite_weights`
            (not all recorded).
        metadata_names: The names of the ``metadata`` entries, in file order
            (``None`` for an unnamed one).
        min_runtime_version: The ``min_runtime_version`` entry's value, its
            NUL padding removed; ``None`` without the entry.
        signatures: The signature definitions, at most the reader's
            ``listed`` of them, in file order; their input and output names
            at most ``listed`` all together (a later one's cut, to none).
        model_metadata: The TFLite Model Metadata, ``None`` without a
            ``TFLITE_METADATA`` entry whose buffer has the ``M001``
            identifier.
        read_bytes: The bytes the read looked at, within
            :attr:`Limits.max_tflite_read_bytes`.
    """

    version: int
    description: str | None
    subgraphs: tuple[TfliteSubgraph, ...]
    inputs: tuple[TfliteTensor, ...]
    outputs: tuple[TfliteTensor, ...]
    operator_codes: tuple[TfliteOperatorCode, ...]
    buffer_count: int
    tensor_count: int
    tensor_types: tuple[tuple[int, int], ...]
    weights: tuple[TfliteWeight, ...] | None
    metadata_names: tuple[str | None, ...]
    min_runtime_version: str | None
    signatures: tuple[TfliteSignature, ...]
    model_metadata: TfliteModelMetadata | None
    read_bytes: int


class BufferBeyondFile(Malformed):
    """A buffer's ``offset`` and ``size`` lead past the end of the file.

    Attributes:
        size: The declared size in bytes.
    """

    def __init__(self, index: int, size: int) -> None:
        super().__init__(f"buffer {index} of {size} bytes runs past the end")
        self.size = size
