# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of a run record, for a caller outside the package: its key
sets, the shape of each setting's value, the fields a default may be
written for and the check itself.

See also: :mod:`pitloom.assemble.spdx3._run_record_check` (the code) and
:mod:`pitloom.assemble.spdx3._run_record` (the writer).
"""

from __future__ import annotations

from pitloom.assemble.spdx3._run_record_check import (
    ASKED_KEY,
    ASKED_KEYS,
    DEFAULT_FIELDS,
    RUN_RECORD_KEYS,
    SCOPE_KEYS,
    SETTING_VALUE_SHAPES,
    run_record_is_valid,
)

__all__ = [
    "ASKED_KEY",
    "ASKED_KEYS",
    "DEFAULT_FIELDS",
    "RUN_RECORD_KEYS",
    "SCOPE_KEYS",
    "SETTING_VALUE_SHAPES",
    "run_record_is_valid",
]
