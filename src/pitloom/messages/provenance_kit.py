# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Model Provenance Kit"
(``provenance-kit`` in :data:`~pitloom.messages.TOPIC_TITLES`): their
entries, their lines and the helpers that say them.

See also: :mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._provenance_scan import (
    KIT_COMMAND,
    KIT_COMMAND_REFUSED_LINE,
    KIT_MISSING_LINE,
    KIT_PATH_REFUSED_LINE,
    KIT_UNCOMPARABLE_LINE,
    KIT_UNKNOWN_VERSION_LINE,
    KIT_UNTESTED_LINE,
    NOT_COMPARED_LINE,
    NOT_SCANNED_LINE,
    OFFLINE_COMPARE_LINE,
    PROVENANCE_KIT_COMMAND_UNUSABLE,
    PROVENANCE_KIT_MISSING,
    PROVENANCE_KIT_UNSUPPORTED,
    PROVENANCE_SCAN_NO_EFFECT,
    PROVENANCE_SCAN_OFFLINE,
    PROVENANCE_SCAN_START_UNUSABLE,
    PROVENANCE_SCAN_UNSAFE,
    PROVENANCE_SCAN_UNUSABLE,
    SCAN_BROKEN_LINE,
    SCAN_EMPTY_LINE,
    SCAN_EXIT_LINE,
    SCAN_HELD_OPEN_LINE,
    SCAN_NO_SIGNALS_LINE,
    SCAN_NOT_STOPPED_LINE,
    SCAN_START_LINE,
    SCAN_TIMEOUT_LINE,
)
from pitloom.messages._provenance_scan_say import (
    kit_command_refused,
    kit_missing,
    kit_not_started,
    kit_on_path_refused,
    say_kit_command,
    say_offline_compare,
    warn_kit_unsupported,
    warn_not_compared,
    warn_not_scanned,
    warn_scan_broken,
    warn_scan_empty,
    warn_scan_exit,
    warn_scan_held_open,
    warn_scan_no_signals,
    warn_scan_not_stopped,
    warn_scan_timeout,
)

__all__ = [
    "KIT_COMMAND",
    "KIT_COMMAND_REFUSED_LINE",
    "KIT_MISSING_LINE",
    "KIT_PATH_REFUSED_LINE",
    "KIT_UNCOMPARABLE_LINE",
    "KIT_UNKNOWN_VERSION_LINE",
    "KIT_UNTESTED_LINE",
    "NOT_COMPARED_LINE",
    "NOT_SCANNED_LINE",
    "OFFLINE_COMPARE_LINE",
    "PROVENANCE_KIT_COMMAND_UNUSABLE",
    "PROVENANCE_KIT_MISSING",
    "PROVENANCE_KIT_UNSUPPORTED",
    "PROVENANCE_SCAN_NO_EFFECT",
    "PROVENANCE_SCAN_OFFLINE",
    "PROVENANCE_SCAN_START_UNUSABLE",
    "PROVENANCE_SCAN_UNSAFE",
    "PROVENANCE_SCAN_UNUSABLE",
    "SCAN_BROKEN_LINE",
    "SCAN_EMPTY_LINE",
    "SCAN_EXIT_LINE",
    "SCAN_HELD_OPEN_LINE",
    "SCAN_NOT_STOPPED_LINE",
    "SCAN_NO_SIGNALS_LINE",
    "SCAN_START_LINE",
    "SCAN_TIMEOUT_LINE",
    "kit_command_refused",
    "kit_missing",
    "kit_not_started",
    "kit_on_path_refused",
    "say_kit_command",
    "say_offline_compare",
    "warn_kit_unsupported",
    "warn_not_compared",
    "warn_not_scanned",
    "warn_scan_broken",
    "warn_scan_empty",
    "warn_scan_exit",
    "warn_scan_held_open",
    "warn_scan_no_signals",
    "warn_scan_not_stopped",
    "warn_scan_timeout",
]
