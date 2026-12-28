# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""Tests that each word of a URL field is read for a credential: a token and
an scp-style address too, which a prose field may hold as text.

See also: test_spdx3_credentials.py in this folder.
"""

from __future__ import annotations

import pytest

from pitloom.export._spdx3_credentials import find_graph_credentials

_TOKEN = f"ghp_{'A1b2' * 9}"


@pytest.mark.parametrize(
    ("value", "kind"),
    [
        (_TOKEN, "token"),
        (f"see {_TOKEN}", "token"),
        ("! https://u:S3CRET@h/x", "secret"),
        ("see u:S3CRET@h:o/r", "scp"),
        ("https:u:S3CRET@h", "secret"),
        ("https://u:S3C RET@h/x", "secret"),
        ("https://u:S3C/RET@h/x", "secret"),
    ],
)
def test_each_word_of_a_url_field_is_read(value: str, kind: str) -> None:
    """One finding, of the credential's kind."""
    graph = [{"spdxId": "urn:a", "software_homePage": value}]
    (found,) = find_graph_credentials(graph)
    assert found.finding.kind == kind and not found.finding.weak


@pytest.mark.parametrize(
    "value",
    ["https://h.example/x", "see https://h:443 or a@b.org", "git@h:o/r", "***:***@h:p"],
)
def test_an_ordinary_url_field_holds_none(value: str) -> None:
    """A port, an account name and a mask are no credential."""
    graph = [{"spdxId": "urn:a", "software_homePage": value}]
    assert not find_graph_credentials(graph)
