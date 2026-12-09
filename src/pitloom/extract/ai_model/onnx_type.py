# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The type of an ONNX model, written only when the graph's own operators
state it: every model operator of one ONNX-ML kind, and nothing else but
data preparation (ruled 2026-12-09).

See also: :mod:`pitloom.extract.ai_model.onnx` (the reader that calls
:func:`onnx_type_of_model`).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any, Final

from pitloom.extract.ai_model._content_claims import record_looked_up
from pitloom.extract.ai_model.coined_words import (
    LINEAR_MODEL,
    SUPPORT_VECTOR_MACHINE,
    TREE_ENSEMBLE,
)

#: Operator domain of the ONNX-ML operators (trees, linear models, SVMs, ...)
ONNX_ML_DOMAIN: Final = "ai.onnx.ml"

#: The default operator domain, in both of its spellings (onnx.proto).
DEFAULT_DOMAINS: Final = frozenset({"", "ai.onnx"})

#: The type of model an ONNX-ML operator (a node's op_type) is, by the
#: operator's own definition (onnx.defs, domain ai.onnx.ml).
ONNX_ML_TYPES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "LinearClassifier": LINEAR_MODEL,
        "LinearRegressor": LINEAR_MODEL,
        "SVMClassifier": SUPPORT_VECTOR_MACHINE,
        "SVMRegressor": SUPPORT_VECTOR_MACHINE,
        "TreeEnsemble": TREE_ENSEMBLE,
        "TreeEnsembleClassifier": TREE_ENSEMBLE,
        "TreeEnsembleRegressor": TREE_ENSEMBLE,
    }
)

#: The other ONNX-ML operators: each prepares, encodes or shapes data or a
#: result and is no model of its own (onnx.defs, domain ai.onnx.ml).
ONNX_ML_PROCESSING: Final = frozenset(
    {
        "ArrayFeatureExtractor",  # selects elements by index
        "Binarizer",  # 0 or 1 against a threshold
        "CastMap",  # a map to a tensor
        "CategoryMapper",  # strings to integers and back
        "DictVectorizer",  # a map to a dense vector
        "FeatureVectorizer",  # joins inputs into one vector
        "Imputer",  # replaces missing values by a constant
        "LabelEncoder",  # one value to another by a table
        "Normalizer",  # scales a row to unit norm
        "OneHotEncoder",  # a category to a one-hot vector
        "Scaler",  # (x - offset) * scale
        "ZipMap",  # scores to a sequence of maps
    }
)

#: Default-domain operators that move, reshape or select values and hold no
#: computation of a model: a graph of an ONNX-ML model may use them around
#: it. Every other default-domain operator (``Relu``, ``MatMul``, ``If``,
#: ...) is "other" and stops the type.
STRUCTURE_ONLY: Final = frozenset(
    {
        "Identity",  # the input, unchanged
        "Cast",  # the same values in another element type
        "Reshape",  # the same values in another shape
        "Flatten",  # the same values as a 2-D tensor
        "Squeeze",  # removes axes of size 1
        "Unsqueeze",  # adds axes of size 1
        "Concat",  # joins tensors along one axis
        "ArgMax",  # the index of the largest value (a label from scores)
    }
)

# AttributeProto.AttributeType values (onnx.proto) of a subgraph attribute
_GRAPH_ATTRIBUTE_TYPES: Final = frozenset({5, 10})  # GRAPH, GRAPHS


def _node_kind(node: Any) -> str | None:
    """The type word of a model node; ``""`` for a preparation node;
    ``None`` for any other node (a subgraph holder, a custom domain or
    an operator of no list, compared whole and as written)."""
    if any(attr.type in _GRAPH_ATTRIBUTE_TYPES for attr in node.attribute):
        return None
    if node.domain == ONNX_ML_DOMAIN:
        if node.op_type in ONNX_ML_PROCESSING:
            return ""
        return ONNX_ML_TYPES.get(node.op_type)
    if node.domain in DEFAULT_DOMAINS and node.op_type in STRUCTURE_ONLY:
        return ""
    return None


def onnx_type_of_model(
    model: Any, label: str, provenance: dict[str, str]
) -> str | None:
    """The type of model the top-level graph states, with its claim.

    Each node of ``graph.node`` is a model node (an operator of
    :data:`ONNX_ML_TYPES`), a preparation node (an operator of
    :data:`ONNX_ML_PROCESSING`, or of :data:`STRUCTURE_ONLY` in the default
    domain) or other. The type is written if and only if there is at
    least one model node, every model node gives the same word, and no
    node is other; the claim then points at the first model node's
    ``op_type`` (``code-lookup``, ``measured``). Otherwise ``None`` and no
    claim: no type is guessed. A node with a subgraph attribute (``If``,
    ``Loop``) or of a custom domain (a call of a local function among
    them) is other; subgraphs and ``model.functions`` are not walked. The
    opset *import* of the ONNX-ML domain is not evidence: exporters such
    as tf2onnx add it to plain neural networks. The nodes are walked once,
    in order, and the walk stops at the first node that ends the rule.
    """
    word: str | None = None
    first = -1
    for index, node in enumerate(model.graph.node):
        kind = _node_kind(node)
        if kind is None or (kind and word is not None and kind != word):
            return None
        if kind and word is None:
            word, first = kind, index
    if word is None:
        return None
    record_looked_up(provenance, "type_of_model", label, f"/graph/node/{first}/op_type")
    return word
