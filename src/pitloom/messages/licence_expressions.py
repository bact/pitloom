# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Licence expressions"
(``licence-expressions`` in :data:`~pitloom.messages.TOPIC_TITLES`): their
entries, their lines and the helpers that say them; and those of the LicenseID
database that reads such a value.

See also: :mod:`pitloom.messages.licences` (the other licence families),
:mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._license_db import (
    DB_MISSING_INFO_LINE,
    DB_MISSING_LINE,
    DB_UNUSABLE_LINE,
    LICENSE_DB_MISSING,
    LICENSE_DB_UNUSABLE,
)
from pitloom.messages._license_expression import (
    INVALID_FIELD_LINE,
    INVALID_LINE,
    LICENSE_EXPRESSION_INVALID,
    LICENSE_EXPRESSION_MALFORMED,
    LICENSE_EXPRESSION_RESOLVED,
    MALFORMED_FIELD_LINE,
    MALFORMED_LINE,
    RESOLVED_FIELD_LINE,
    RESOLVED_LINE,
)
from pitloom.messages._license_say import (
    say_license_db_missing,
    say_license_resolved,
    warn_license_db_unusable,
    warn_license_refused,
)

__all__ = [
    "DB_MISSING_INFO_LINE",
    "DB_MISSING_LINE",
    "DB_UNUSABLE_LINE",
    "LICENSE_DB_MISSING",
    "LICENSE_DB_UNUSABLE",
    "say_license_db_missing",
    "warn_license_db_unusable",
    "INVALID_FIELD_LINE",
    "INVALID_LINE",
    "LICENSE_EXPRESSION_INVALID",
    "LICENSE_EXPRESSION_MALFORMED",
    "LICENSE_EXPRESSION_RESOLVED",
    "MALFORMED_FIELD_LINE",
    "MALFORMED_LINE",
    "RESOLVED_FIELD_LINE",
    "RESOLVED_LINE",
    "say_license_resolved",
    "warn_license_refused",
]
