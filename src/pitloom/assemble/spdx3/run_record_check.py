# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of a run record, for a caller outside the package: its key
sets, the shape of each setting's value, the name a setting may have, the
fields a default is known for, the name another field may have, the check
itself and the settings it does not know.

See also: :mod:`pitloom.assemble.spdx3._run_record_check` (the code) and
:mod:`pitloom.assemble.spdx3._run_record` (the writer).
"""

from __future__ import annotations

from pitloom.assemble.spdx3._run_record_check import (
    ASKED_KEY,
    ASKED_KEYS,
    DEFAULT_FIELD_MAX,
    DEFAULT_FIELD_PATTERN,
    DEFAULT_FIELDS,
    DEFAULT_WORDS,
    RUN_RECORD_KEYS,
    SCOPE_KEYS,
    SETTING_VALUE_SHAPES,
    UNKNOWN_SETTING_MAX,
    UNKNOWN_SETTING_PATTERN,
    known_defaults,
    run_record_is_valid,
    unknown_settings,
)

__all__ = [
    "ASKED_KEY",
    "ASKED_KEYS",
    "DEFAULT_FIELDS",
    "DEFAULT_FIELD_MAX",
    "DEFAULT_FIELD_PATTERN",
    "DEFAULT_WORDS",
    "RUN_RECORD_KEYS",
    "SCOPE_KEYS",
    "SETTING_VALUE_SHAPES",
    "UNKNOWN_SETTING_MAX",
    "UNKNOWN_SETTING_PATTERN",
    "known_defaults",
    "run_record_is_valid",
    "unknown_settings",
]
