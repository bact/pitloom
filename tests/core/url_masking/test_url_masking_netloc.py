# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.url_masking._netloc` (a URL with no scheme, a
URL cut inside its password), the version of a PURL
(:mod:`pitloom.core.url_masking._purl_parts`) and an empty parameter, in the
detector and the masker."""

from __future__ import annotations

import pytest

from pitloom.core.url_masking import (
    cut_urls,
    find_url_credentials,
    masked_given_path,
)

_SECRET = "FAKEpw12345"
_NETLOC = f"//u:{_SECRET}@h.example/x"


@pytest.mark.parametrize("line", [False, True], ids=["path", "line"])
@pytest.mark.parametrize(
    ("text", "shown"),
    [
        (_NETLOC, "//***:***@h.example/x"),
        (f"//{_SECRET}@h.example/x", "//***:***@h.example/x"),
        (f"///u:{_SECRET}@h.example/x", "///***:***@h.example/x"),
        (f"foo==={_NETLOC}", "foo===//***:***@h.example/x"),
        (f"LicenseRef-{_NETLOC}", "LicenseRef-//***:***@h.example/x"),
        (f"%2F%2Fu:{_SECRET}%40h.example/x", "//***:***@h.example/x"),
        (f"a {_NETLOC} {_NETLOC}", "a " + " ".join(["//***:***@h.example/x"] * 2)),
        (f"pkg:pypi/foo@alice:{_SECRET}@h:o/r?a=b#c", "pkg:pypi/foo@***?a=b#c"),
        (f"pkg:pypi/foo@alice%3A{_SECRET}%40h%3Ao%2Fr", "pkg:pypi/foo@***"),
        (f"pkg:pypi/foo%40alice%3A{_SECRET}%40h%3Ao%2Fr", "pkg:pypi/foo@***"),
        (f"pkg:npm/%40s/n@alice:{_SECRET}@h:o/r", "pkg:npm/@s/n@***"),
    ],
)
def test_it_is_found_and_masked(text: str, shown: str, line: bool) -> None:
    masked = masked_given_path(text, line=line)
    assert _SECRET not in masked
    assert masked == shown or masked == shown.replace("@s", "%40s")
    assert masked_given_path(masked, line=line) == masked
    found = find_url_credentials(text, account=True, embedded=True)
    assert found and not any(hit.weak for hit in found)
    assert not any(_SECRET in hit.shown for hit in found)


@pytest.mark.parametrize(
    "text",
    [
        "//h.example/x",
        "//h.example/@user",
        "//h.example?mail=a@b.example",
        "//h.example:80?mail=a@b.example",
        "see //server/share/a@b",
        "see //todo@me",
        "// a comment, a:b@c",
        "a//b:c@d",
        "/a//b:c@d",
        "https://h.example//u:p@x",
        "pkg:npm/%40scope/name@1.0",
        "pkg:npm/@scope/name@1.0",
        "pkg:docker/python@sha256:abc",
        "pkg:generic/x@1:2.0",
        "https://h.example/x?page_token=",
        "https://h.example/x?token=&page=2",
        "https://h.example/x?token= ",
        "https://h.example/x?next=%2Fcb%3Ftoken%3D",
        "https://h.example/x#access_token=",
    ],
)
def test_it_is_no_credential(text: str) -> None:
    assert not find_url_credentials(text, account=True, embedded=True)


@pytest.mark.parametrize("mark", list("'\"`<>,;"))
def test_a_url_a_mark_cuts_in_its_password_is_whole(mark: str) -> None:
    url = f"//u:a{mark}{_SECRET}@h.example/x"
    assert cut_urls(f"see https:{url} b") == [url]


@pytest.mark.parametrize(
    "text",
    [
        '{"url":"https://h.example:80","mail":"a@b.example"}',
        '{"url":"https://h.example","mail":"a:b@c.example"}',
        "https://h.example/a:b,c@d.example",
        "Ann <https://h.example:8080>, bob@x.example",
        "https://h.example:443,ann@b.example",
        "https://h.example: a,b@c.example",
        "https://u:pw@h.example/a,b",
        "https://u:a'b",
        '{"ci":"https://ci.example","ok":true,"by":"a@b.example"}',
        '{"r":"https://r.example","n":null,"dep":"react@18.0"}',
        '{"r":"https://r.example","n":-1,"l":["a@b.example"]}',
        "https://h.example,tel:+1-555,a@b.example",
    ],
)
def test_a_mark_after_a_host_cuts_nothing(text: str) -> None:
    assert not cut_urls(text)
