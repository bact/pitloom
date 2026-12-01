# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a path leaked into a written SBOM: JSON escapes a backslash, so a
Windows path (``C:\\Users\\...``) is in the text as ``C:\\\\Users\\\\...``, and
a check of the raw spelling alone passes there whatever the SBOM holds."""

from __future__ import annotations

import json
import os


def assert_no_path(path: str | os.PathLike[str], text: str) -> None:
    """Assert that *path* is in *text* neither as written nor as JSON writes
    it in a string."""
    raw = os.fspath(path)
    assert raw not in text
    assert json.dumps(raw)[1:-1] not in text
