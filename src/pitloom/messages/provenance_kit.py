# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Model Provenance Kit reports"
(``provenance-kit`` in :data:`~pitloom.messages.TOPIC_TITLES`): their
entries, their lines and the helpers that say them.

See also: :mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._provenance_report import (
    BASE_MODEL_AMBIGUOUS,
    BASE_MODEL_CONFLICT,
    CONFIG_LINE,
    LOCAL_OTHER_LINE,
    MODEL_CONFIG_CONFLICT,
    NO_MODEL_LINE,
    NOT_A_REPORT_LINE,
    NOT_MATCHED_LINE,
    PROVENANCE_REPORT_MALFORMED,
    PROVENANCE_REPORT_NO_EFFECT,
    SHORT_NAME_LINE,
    UNCONFIRMED_SUMMARY,
    UNDECLARED_LINE,
)
from pitloom.messages._provenance_report_say import (
    not_a_report_error,
    say_unconfirmed,
    warn_config_conflict,
    warn_local_other,
    warn_not_matched,
    warn_report_unbound,
    warn_short_name,
    warn_undeclared,
)
from pitloom.messages._provenance_scan import (
    KIT_COMMAND,
    KIT_COMMAND_REFUSED_LINE,
    KIT_PATH_REFUSED_LINE,
    KIT_UNCOMPARABLE_LINE,
    KIT_UNKNOWN_VERSION_LINE,
    KIT_UNTESTED_LINE,
    NOT_COMPARED_LINE,
    NOT_SCANNED_LINE,
    PROVENANCE_KIT_COMMAND_UNUSABLE,
    PROVENANCE_KIT_MISSING,
    PROVENANCE_KIT_UNTESTED,
    PROVENANCE_SCAN_NO_EFFECT,
    PROVENANCE_SCAN_START_UNUSABLE,
    PROVENANCE_SCAN_UNUSABLE,
    SCAN_BROKEN_LINE,
    SCAN_EMPTY_LINE,
    SCAN_EXIT_LINE,
    SCAN_START_LINE,
    SCAN_TIMEOUT_LINE,
)
from pitloom.messages._provenance_scan_say import (
    kit_command_refused,
    kit_missing,
    kit_not_started,
    kit_on_path_refused,
    say_kit_command,
    warn_kit_untested,
    warn_not_compared,
    warn_not_scanned,
    warn_report_refused,
    warn_scan_broken,
    warn_scan_empty,
    warn_scan_exit,
    warn_scan_timeout,
)

__all__ = [
    "KIT_COMMAND",
    "KIT_COMMAND_REFUSED_LINE",
    "KIT_PATH_REFUSED_LINE",
    "KIT_UNCOMPARABLE_LINE",
    "KIT_UNKNOWN_VERSION_LINE",
    "KIT_UNTESTED_LINE",
    "PROVENANCE_KIT_COMMAND_UNUSABLE",
    "NOT_COMPARED_LINE",
    "NOT_SCANNED_LINE",
    "PROVENANCE_KIT_MISSING",
    "PROVENANCE_KIT_UNTESTED",
    "PROVENANCE_SCAN_NO_EFFECT",
    "PROVENANCE_SCAN_START_UNUSABLE",
    "PROVENANCE_SCAN_UNUSABLE",
    "SCAN_BROKEN_LINE",
    "SCAN_EMPTY_LINE",
    "SCAN_EXIT_LINE",
    "SCAN_START_LINE",
    "SCAN_TIMEOUT_LINE",
    "kit_command_refused",
    "kit_missing",
    "kit_not_started",
    "kit_on_path_refused",
    "say_kit_command",
    "warn_kit_untested",
    "warn_not_compared",
    "warn_not_scanned",
    "warn_report_refused",
    "warn_scan_broken",
    "warn_scan_empty",
    "warn_scan_exit",
    "warn_scan_timeout",
    "BASE_MODEL_AMBIGUOUS",
    "BASE_MODEL_CONFLICT",
    "CONFIG_LINE",
    "LOCAL_OTHER_LINE",
    "MODEL_CONFIG_CONFLICT",
    "NOT_A_REPORT_LINE",
    "NOT_MATCHED_LINE",
    "NO_MODEL_LINE",
    "PROVENANCE_REPORT_MALFORMED",
    "PROVENANCE_REPORT_NO_EFFECT",
    "SHORT_NAME_LINE",
    "UNCONFIRMED_SUMMARY",
    "UNDECLARED_LINE",
    "not_a_report_error",
    "say_unconfirmed",
    "warn_config_conflict",
    "warn_local_other",
    "warn_not_matched",
    "warn_report_unbound",
    "warn_short_name",
    "warn_undeclared",
]
