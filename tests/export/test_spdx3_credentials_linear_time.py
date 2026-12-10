# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests that the credential check of an SBOM graph
(:func:`pitloom.export._spdx3_credentials.check_graph_credentials`) reads a
long value in time linear in its length.

See also: tests/export/test_spdx3_credentials.py (what the check finds),
tests/_linear_time.py (the measurement) and
tests/core/url_masking/test_url_masking_linear_time.py (the masker alone).
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import check_graph_credentials
from tests._linear_time import assert_linear_time

#: The time a run takes depends on the operating system's clock and
#: scheduler (tests/_linear_time.py): run on every OS.
pytestmark = pytest.mark.platform

_REFUSE = CredentialPolicy(refuse=True)

#: Each long value holding no credential: the field holding it, its text of
#: about *n* characters, and the size its short text is sized from (the
#: search starts at a sixteenth of it; tests/_linear_time.py grows it as
#: needed: the ``@`` run is fast, about 0.4 ms at 200k characters).
_LONG: dict[str, tuple[str, Callable[[int], str], int]] = {
    "url-path": ("software_homePage", lambda n: "https://h/" + "a" * n, 160_000),
    "at-space-run": ("software_homePage", lambda n: "@ " * (n // 2), 200_000),
    "id-colon-run": ("spdxId", lambda n: "urn:" + "x:" * (n // 2), 16_000),
}


@pytest.mark.parametrize("shape", sorted(_LONG))
def test_a_long_value_is_checked_in_linear_time(shape: str) -> None:
    """Checking a value sixteen times as long takes about sixteen times as
    long (a quadratic scan: 256). The ratio, not a wall-clock bound
    (tests/_linear_time.py)."""
    field, make, short = _LONG[shape]
    assert_linear_time(
        lambda text: check_graph_credentials([{field: text}], _REFUSE), make, short
    )
