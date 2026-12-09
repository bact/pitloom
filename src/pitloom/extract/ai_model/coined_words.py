# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fact words Pitloom coins: a value a model reader writes that the
file does not hold as text (ruled 2026-12-09: plain lower-case English,
listed in one table, ``docs/ai-model-formats-fields.md``, "Words Pitloom
writes"). A value read from the file as text, or a name a format's own
library gives a stored code, keeps the form of its source and is not
listed. Every reader takes these words from here, never as a literal.

See also: :mod:`pitloom.extract.ai_model.onnx_type` (the ONNX-ML table),
tests/extract/ai_model/test_coined_words.py (the page and the readers held
to this module).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

# type_of_model
CONDITIONAL_RANDOM_FIELD: Final = "conditional random field"
LINEAR_MODEL: Final = "linear model"
SUPPORT_VECTOR_MACHINE: Final = "support vector machine"
TREE_ENSEMBLE: Final = "tree ensemble"

# domain
NATURAL_LANGUAGE_PROCESSING: Final = "natural language processing"
TEXT_CLASSIFICATION: Final = "text classification"

# quantization
PRODUCT_QUANTIZATION: Final = "product quantization"

# properties.format_detail
RAW_PICKLE: Final = "raw pickle"

#: Each coined word of a field, by the field's name in the model metadata.
COINED_TYPES: Final = (
    CONDITIONAL_RANDOM_FIELD,
    LINEAR_MODEL,
    SUPPORT_VECTOR_MACHINE,
    TREE_ENSEMBLE,
)
COINED_DOMAINS: Final = (NATURAL_LANGUAGE_PROCESSING, TEXT_CLASSIFICATION)
COINED_QUANTIZATIONS: Final = (PRODUCT_QUANTIZATION,)
COINED_FORMAT_DETAILS: Final = (RAW_PICKLE,)

#: Every coined word -> its field, in the order of the user page's table.
COINED_WORDS: Final[Mapping[str, str]] = MappingProxyType(
    {
        **dict.fromkeys(COINED_TYPES, "type_of_model"),
        **dict.fromkeys(COINED_DOMAINS, "domain"),
        **dict.fromkeys(COINED_QUANTIZATIONS, "quantization"),
        **dict.fromkeys(COINED_FORMAT_DETAILS, "properties.format_detail"),
    }
)
