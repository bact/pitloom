# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The value types of a GGUF file: their codes, names and sizes.

A value of a type in :data:`SCALAR_FORMATS` has a fixed size; a string
(:data:`STRING`) and an array (:data:`ARRAY`) have the size they state.

See also: :mod:`.gguf_header` (the reader of the header).
"""

from __future__ import annotations

__all__ = ["ARRAY", "SCALAR_FORMATS", "STRING", "UINT32", "VALUE_TYPE_NAMES"]

UINT32 = 4
STRING = 8
ARRAY = 9
#: The value type names, as the ``gguf`` package spells them.
VALUE_TYPE_NAMES = {
    0: "UINT8",
    1: "INT8",
    2: "UINT16",
    3: "INT16",
    4: "UINT32",
    5: "INT32",
    6: "FLOAT32",
    7: "BOOL",
    8: "STRING",
    9: "ARRAY",
    10: "UINT64",
    11: "INT64",
    12: "FLOAT64",
}
#: The ``struct`` format of each value type of a fixed size, by its code.
SCALAR_FORMATS = {
    0: "B",
    1: "b",
    2: "H",
    3: "h",
    4: "I",
    5: "i",
    6: "f",
    7: "?",
    10: "Q",
    11: "q",
    12: "d",
}
