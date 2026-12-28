# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""Tests that each word of a URL field is read for a credential: a token and
an scp-style address too, which a prose field may hold as text.

See also: test_spdx3_credentials.py in this folder.
"""

from __future__ import annotations

from typing import Any

import pytest

from pitloom.export._spdx3_credentials import GraphFinding, find_graph_credentials

_TOKEN = f"ghp_{'A1b2' * 9}"


def _one(graph: list[dict[str, Any]]) -> GraphFinding:
    """The one finding of *graph*."""
    found = find_graph_credentials(graph)
    assert len(found) == 1, found
    return found[0]


@pytest.mark.parametrize(
    ("value", "kind"),
    [
        (_TOKEN, "token"),
        (f"see {_TOKEN}", "token"),
        ("! https://u:S3CRET@h/x", "secret"),
        ("see u:S3CRET@h:o/r", "scp"),
        ("https:u:S3CRET@h", "secret"),
        ("https://u:S3C RET@h/x", "secret"),
        ("https://u:S3C/RET@h.org/x", "secret"),
    ],
)
def test_each_word_of_a_url_field_is_read(value: str, kind: str) -> None:
    """One finding, of the credential's kind."""
    graph = [{"spdxId": "urn:a", "software_homePage": value}]
    found = _one(graph)
    assert found.finding.kind == kind and not found.finding.weak


@pytest.mark.parametrize(
    "value", ["see https://u:S3C RET@h/x", "see https:u:S3CRET@h, or a@b.org"]
)
def test_a_comment_is_read_for_a_loose_url(value: str) -> None:
    """A comment is read by its words, and a password with a space in one."""
    found = _one([{"spdxId": "urn:a", "comment": value}])
    assert found.finding.kind == "secret" and "S3C" not in found.finding.shown


@pytest.mark.parametrize(
    "value",
    [
        "https://h.example/x",
        "see https://h:443 or a@b.org",
        "git@h:o/r",
        "***:***@h:p",
        f"see https://h/%67{_TOKEN[1:]}",
    ],
)
def test_an_ordinary_url_field_holds_none(value: str) -> None:
    """A port, an account name and a mask are no credential; a token that is
    percent-encoded is told in an identifier only."""
    graph = [{"spdxId": "urn:a", "software_homePage": value}]
    assert not find_graph_credentials(graph)
