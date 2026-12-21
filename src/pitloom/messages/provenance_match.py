# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Model Provenance Kit
findings" (``provenance-match`` in :data:`~pitloom.messages.TOPIC_TITLES`):
what a run of the kit reported, and how it is tied to the model; their
entries, their lines and the helpers that say them.

See also: :mod:`pitloom.messages.provenance_kit` (running the kit),
:mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._provenance_match import (
    BASE_MODEL_AMBIGUOUS,
    BASE_MODEL_CONFLICT,
    CONFIG_LINE,
    MODEL_CONFIG_CONFLICT,
    NOT_A_REPORT_LINE,
    NOT_MATCHED_LINE,
    OWN_NAME_LINE,
    PROVENANCE_REPORT_MALFORMED,
    REPORT_NOT_JSON_LINE,
    REPORT_NOT_OBJECT_LINE,
    REPORT_TOO_DEEP_LINE,
    SHORT_NAME_LINE,
    UNATTRIBUTED_LINE,
    UNCONFIRMED_SUMMARY,
    UNDECLARED_LINE,
    UNNAMED_LINE,
)
from pitloom.messages._provenance_match_say import (
    say_own_name,
    say_unconfirmed,
    warn_config_conflict,
    warn_not_a_report,
    warn_not_matched,
    warn_report_not_json,
    warn_report_not_object,
    warn_report_too_deep,
    warn_short_name,
    warn_unattributed,
    warn_undeclared,
    warn_unnamed,
)

__all__ = [
    "BASE_MODEL_AMBIGUOUS",
    "BASE_MODEL_CONFLICT",
    "CONFIG_LINE",
    "MODEL_CONFIG_CONFLICT",
    "NOT_A_REPORT_LINE",
    "NOT_MATCHED_LINE",
    "OWN_NAME_LINE",
    "PROVENANCE_REPORT_MALFORMED",
    "REPORT_NOT_JSON_LINE",
    "REPORT_NOT_OBJECT_LINE",
    "REPORT_TOO_DEEP_LINE",
    "SHORT_NAME_LINE",
    "UNATTRIBUTED_LINE",
    "UNCONFIRMED_SUMMARY",
    "UNDECLARED_LINE",
    "UNNAMED_LINE",
    "say_own_name",
    "say_unconfirmed",
    "warn_config_conflict",
    "warn_not_a_report",
    "warn_not_matched",
    "warn_report_not_json",
    "warn_report_not_object",
    "warn_report_too_deep",
    "warn_short_name",
    "warn_unattributed",
    "warn_undeclared",
    "warn_unnamed",
]
