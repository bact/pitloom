# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The address asked for as the run record keeps it, and a URL or a name
with no credential in it (:mod:`pitloom.core.asked_address`)."""

from __future__ import annotations

from urllib.parse import quote

import pytest

from pitloom.core.asked_address import (
    asked_address,
    asked_target,
    masked_folder,
    without_credentials,
)
from pitloom.core.url_masking import find_url_credentials

_TOKEN = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"


@pytest.mark.parametrize(
    ("typed", "kept"),
    [
        (" https://h.org/g/p/-/tree/main?x=1#y ", "https://h.org/g/p/-/tree/main"),
        ("https://H.org:8443/g/p.git/", "https://H.org:8443/g/p.git/"),
        ("https://h.org/g/a%20b", "https://h.org/g/a%20b"),
    ],
    ids=["query-and-fragment", "case-port-slash", "encoded"],
)
def test_an_address_is_kept_as_typed(typed: str, kept: str) -> None:
    assert asked_address(typed) == asked_target(typed) == kept


@pytest.mark.parametrize(
    ("typed", "kept"),
    [
        ("https://user:s3cret@h.org/g/p", "https://h.org/g/p"),
        ("https://s3cret@h.org/g/p", "https://h.org/g/p"),
        ("https://u:p@s3cret@h.org/g/p", "https://h.org/g/p"),
        ("https://h.org/g/p?private_token=s3cret", "https://h.org/g/p"),
        ("https://h.org/g/p;token=s3cret", "https://h.org/g/p;token"),
        ("https://h.org/g/p%3Ftoken%3Ds3cret", "https://h.org/g/p"),
        (f"https://h.org/{_TOKEN}/p", "https://h.org/ghp_***/p"),
    ],
    ids=["password", "user", "at", "query", "path-param", "encoded-query", "token"],
)
def test_no_credential_is_kept(typed: str, kept: str) -> None:
    held = asked_target(typed)
    assert held == kept
    assert "s3cret" not in held and _TOKEN not in held
    assert not find_url_credentials(held)
    assert not find_url_credentials(f"git+{held}@{'a' * 40}", embedded=True)


def test_a_name_keeps_all_but_a_tokens_shape() -> None:
    assert without_credentials("refs/heads/feature/x@y=z") == "refs/heads/feature/x@y=z"
    assert without_credentials(f"refs/heads/{_TOKEN}") == "refs/heads/ghp_***"


@pytest.mark.parametrize(
    ("name", "kept"),
    [
        ("svc/a=b?c", "svc/a=b?c"),
        ("a=***", "a=***"),
        ("a?token=s3cret&b=1", "a?token***&b=1"),
        ("x%3Ftoken%3Ds3cret", "x?token***"),
        ("http://u:s3cret@h/x", "http://***h/x"),
        (f"a/{_TOKEN}", "a/ghp_***"),
    ],
    ids=["plain", "stars", "parameter", "encoded", "user", "token"],
)
def test_a_masked_folder_reads_as_no_credential(name: str, kept: str) -> None:
    """In the location, encoded, it is neither warned of nor refused."""
    assert masked_folder(name) == kept
    location = f"git+https://h.org/g/p@{'a' * 40}#subdirectory={quote(kept)}"
    assert not find_url_credentials(location, embedded=True)
