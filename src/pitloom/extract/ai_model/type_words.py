# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The type-of-model words Pitloom coins: a word a reader writes that the
file does not hold as text (ruled 2026-12-09: plain lower-case English,
listed in one table, ``docs/ai-model-formats-fields.md``). A type read
from the file as text keeps the form of its source and is not listed.

See also: :mod:`pitloom.extract.ai_model.onnx_type` (the ONNX-ML table),
:mod:`pitloom.extract.ai_model.crfsuite`.
"""

from __future__ import annotations

from typing import Final

LINEAR_MODEL: Final = "linear model"
SUPPORT_VECTOR_MACHINE: Final = "support vector machine"
TREE_ENSEMBLE: Final = "tree ensemble"
CONDITIONAL_RANDOM_FIELD: Final = "conditional random field"

#: Every coined type word, in the order of the user page's table.
COINED_TYPE_WORDS: Final = (
    CONDITIONAL_RANDOM_FIELD,
    LINEAR_MODEL,
    SUPPORT_VECTOR_MACHINE,
    TREE_ENSEMBLE,
)
