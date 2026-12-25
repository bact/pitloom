# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Dependencies"
(``dependencies`` in :data:`~pitloom.messages.TOPIC_TITLES`): their
entries, their lines and the helpers that say them.

See also: :mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._dependency import (
    CAUSE_LINES,
    DECLARED_PIN_OVER_PLACEHOLDER_LINE,
    DECLARED_PLACEHOLDER_LINE,
    DEPENDENCY_LOCAL_SOURCE_LINE,
    DEPENDENCY_NAME_AMBIGUOUS,
    DEPENDENCY_NOT_CONVERTIBLE_LINE,
    DEPENDENCY_NOT_PEP_508_LINE,
    DEPENDENCY_PIN_CONFLICT,
    DEPENDENCY_PIN_NOT_HERE,
    DEPENDENCY_PIN_PLACEHOLDER,
    DEPENDENCY_UNLISTED_OPTIONAL_LINE,
    DIRECT_REFERENCE_LINE,
    EXACT_PIN_KEPT_LINE,
    EXTRA_CYCLE_LINE,
    EXTRA_GATE_AMBIGUOUS,
    EXTRA_GATE_UNUSABLE,
    EXTRA_MARKER_LINE,
    EXTRA_NOT_PEP_508_LINE,
    EXTRA_UNDECLARED_DEPENDENCY_LINE,
    EXTRA_UNDECLARED_EXTRA_LINE,
    GATE_LINE,
    JOINED_LINE,
    LOCKED_KEPT_LINE,
    LOCKED_OVER_PLACEHOLDER_LINE,
    LOCKED_PLACEHOLDER_LINE,
    LOCKED_UNCHECKED_LINE,
    PIN_NOT_HERE_LINE,
    PLACEHOLDER_DROPPED_LINE,
    REQUIRED_LINE,
    REQUIREMENT_INVALID,
    REQUIREMENT_UNUSABLE,
    SELF_GATE_LINE,
)
from pitloom.messages._environment import (
    ENVIRONMENT_UNREADABLE,
    EXITED_LINE,
    NO_DEPENDENCY_KEY,
    NO_OUTPUT,
    NO_PACKAGE_KEY,
    NOT_A_LIST,
    NOT_JSON_LINE,
    NOT_PARSED_LINE,
    NOT_RUN_LINE,
    SHAPE_LINE,
    SHAPE_PROBLEMS,
)
from pitloom.messages._environment_say import (
    pipdeptree_exited,
    pipdeptree_not_json,
    pipdeptree_not_run,
    pipdeptree_shape,
)
from pitloom.messages._lock_say import (
    Cause,
    say_direct_reference,
    warn_extra_gate_ambiguous,
    warn_extra_gate_unusable,
    warn_required_not_pep508,
    warn_skipped_dependency,
    warn_skipped_extra_entry,
)
from pitloom.messages._pin_say import (
    say_declared_placeholder,
    say_locked_placeholder,
    say_pin_not_here,
)

__all__ = [
    "CAUSE_LINES",
    "Cause",
    "DECLARED_PIN_OVER_PLACEHOLDER_LINE",
    "DECLARED_PLACEHOLDER_LINE",
    "DEPENDENCY_LOCAL_SOURCE_LINE",
    "DEPENDENCY_NAME_AMBIGUOUS",
    "DEPENDENCY_NOT_CONVERTIBLE_LINE",
    "DEPENDENCY_NOT_PEP_508_LINE",
    "DEPENDENCY_PIN_CONFLICT",
    "DEPENDENCY_PIN_NOT_HERE",
    "DEPENDENCY_PIN_PLACEHOLDER",
    "DEPENDENCY_UNLISTED_OPTIONAL_LINE",
    "DIRECT_REFERENCE_LINE",
    "ENVIRONMENT_UNREADABLE",
    "EXACT_PIN_KEPT_LINE",
    "EXITED_LINE",
    "EXTRA_CYCLE_LINE",
    "EXTRA_GATE_AMBIGUOUS",
    "EXTRA_GATE_UNUSABLE",
    "EXTRA_MARKER_LINE",
    "EXTRA_NOT_PEP_508_LINE",
    "EXTRA_UNDECLARED_DEPENDENCY_LINE",
    "EXTRA_UNDECLARED_EXTRA_LINE",
    "GATE_LINE",
    "JOINED_LINE",
    "LOCKED_KEPT_LINE",
    "LOCKED_OVER_PLACEHOLDER_LINE",
    "LOCKED_PLACEHOLDER_LINE",
    "LOCKED_UNCHECKED_LINE",
    "NOT_A_LIST",
    "NOT_JSON_LINE",
    "NOT_PARSED_LINE",
    "NOT_RUN_LINE",
    "NO_DEPENDENCY_KEY",
    "NO_OUTPUT",
    "NO_PACKAGE_KEY",
    "PIN_NOT_HERE_LINE",
    "PLACEHOLDER_DROPPED_LINE",
    "REQUIRED_LINE",
    "REQUIREMENT_INVALID",
    "REQUIREMENT_UNUSABLE",
    "SELF_GATE_LINE",
    "SHAPE_LINE",
    "SHAPE_PROBLEMS",
    "pipdeptree_exited",
    "pipdeptree_not_json",
    "pipdeptree_not_run",
    "pipdeptree_shape",
    "say_declared_placeholder",
    "say_direct_reference",
    "say_locked_placeholder",
    "say_pin_not_here",
    "warn_extra_gate_ambiguous",
    "warn_extra_gate_unusable",
    "warn_required_not_pep508",
    "warn_skipped_dependency",
    "warn_skipped_extra_entry",
]
