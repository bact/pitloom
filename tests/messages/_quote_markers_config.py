# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The marker texts of the configuration's families.

See also: tests/messages/_quote_markers.py (the others).
"""

from __future__ import annotations

#: As :data:`tests.messages._quote_markers.MARKERS`, for the configuration.
CONFIG_MARKERS: dict[str, tuple[str, ...]] = {
    "config-invalid": (": must be ",),
    "config-malformed": ("not valid TOML; ", "TOML not parsed; ", "not valid INI"),
    "config-moved": (": moved to ",),
    "config-unknown-key": (
        "unknown key",
        "only enabled and Hatchling's own hook keys",
    ),
    "config-unsafe": (
        "[tool.pitloom] settings are ignored",
        "build-time code of the downloaded",
    ),
}
