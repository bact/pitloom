# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A URL in a PURL whose user information is masked: its ``@`` is written
percent-encoded.

See also: tests/export/test_spdx3_credentials_masks.py (the other masks),
tests/assemble/test_dataset_conflict_credentials.py (such a PURL written).
"""

from __future__ import annotations

import pytest

from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import check_graph_credentials

_PURL = "pkg:generic/d@1?download_url="


def _refused(url: str) -> bool:
    graph = [{"type": "P", "spdxId": "p", "software_packageUrl": _PURL + url}]
    try:
        check_graph_credentials(graph, CredentialPolicy(refuse=True))
    except ValueError:
        return True
    return False


@pytest.mark.parametrize(
    "url",
    [
        "https://***:***%40x.org/a",
        "https%3A%2F%2F***:***%40x.org%2Fa",
        "https://***:***%40x.org/a&vcs_url=git%2Bhttps://***:***%40x.org/b",
        "https://***:***%40x.org/a%20b",
        "https://***:***%2540x.org/a",
    ],
    ids=["plain", "encoded", "two", "space", "twice-encoded"],
)
def test_a_mask_before_an_encoded_at_sign_is_no_credential(url: str) -> None:
    assert not _refused(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://***:***%40word@host/a",
        "https://***:***%40word%40host/a",
        "https://***:***%40wo/rd@host/a",
        "https://***:***%40wo?rd@host/a",
        "https://***:***%40wo%2Frd%40host/a",
        "https://***:***%2540word%2540host/a",
        "https://***:***%2540word@host/a",
        "https://bob:FAKEpw12345%40x.org/a",
        "https://***:***%40x.org/a&vcs_url=https://bob:FAKEpw12345%40x.org/b",
    ],
    ids=[
        "raw",
        "encoded",
        "slash",
        "query",
        "encoded-slash",
        "twice",
        "twice-raw",
        "none",
        "second",
    ],
)
def test_a_password_with_an_at_sign_after_a_mask_is_one(url: str) -> None:
    assert _refused(url)
