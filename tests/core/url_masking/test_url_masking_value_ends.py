# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a secret value ends in a path as given: a Package URL's runs over
white space as another URL's does, and a value that holds a URL runs over
that URL's user information.

See also: test_url_masking_nested_values.py (values percent-decoded),
test_url_masking_linear_time.py (the timing shapes).
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from pitloom.core.url_masking import _mask, masked_given_path

_PURL = "pkg:pypi/x@1.0?"
#: Each white space a masked text may be marked with.
_MARKS = "".join(map(chr, range(0x2000, 0x200B)))
_NESTED = f"{_PURL}download_url=https://h.example/a?secret=S3C"


@pytest.mark.parametrize(
    ("text", "masked", "line_masked"),
    [
        (f"{_NESTED}\nRET", f"{_PURL}download_url=***", "***\nRET"),
        (f"{_NESTED}\tR ET", f"{_PURL}download_url=***", "***\tR ET"),
        (f"{_NESTED}\nRET&a=1", f"{_PURL}download_url=***&a=1", "***\nRET&a=1"),
        (f"{_NESTED}\nRET#sub", f"{_PURL}download_url=***#sub", "***\nRET#sub"),
        (f"{_PURL}token=S3C'\nRET", f"{_PURL}token=***", "***'\nRET"),
        (f"{_PURL}token=S3C%0AR\nET", f"{_PURL}token=***", "***\nET"),
        (
            f"{_PURL}download_url=https%3A%2F%2Fh%2Fa%3Ftoken%3DS3C\nRET",
            f"{_PURL}download_url=***",
            "***\nRET",
        ),
    ],
    ids=["line-end", "tab", "next-qualifier", "subpath", "mark", "encoded", "decoded"],
)
def test_a_purl_value_runs_over_white_space(
    text: str, masked: str, line_masked: str
) -> None:
    """The value is masked whole in a path; in a line, where a space ends a
    Package URL, the next word is kept."""
    assert masked_given_path(text) == masked
    assert masked_given_path(text, line=True).endswith(line_masked)


@pytest.mark.parametrize(
    "text",
    [
        "pkg:pypi/x@1.0 is\nread",
        "pkg:pypi/x@1.0?a=1\nread",
        "pkg:pypi/x@1.0?token=***&a=1\nread",
        "pkg:pypi/x@1.0?token=***\nread",
        "a\u2000text of pkg:pypi/x@1.0",
    ],
    ids=["no-value", "plain-value", "value-before", "value-masked", "rare-space"],
)
def test_a_text_after_a_purl_with_no_open_secret_is_kept(text: str) -> None:
    assert masked_given_path(text) == text


def test_a_text_after_a_masked_purl_is_kept_when_its_end_is_no_secret() -> None:
    text = f"{_PURL}token=S3CRET&a=1\nread"
    assert masked_given_path(text) == f"{_PURL}token=***&a=1\nread"
    assert masked_given_path(f"({_PURL}token=S3CRET).") == f"({_PURL}token=***)."


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        (
            f"{_PURL}token=S3C https://h/p?page=1&token=S3C",
            f"{_PURL}token=***&token=***",
        ),
        (
            f"{_PURL}token=S3C\nhttps://h/p#sig=S3C R",
            f"{_PURL}token=***",
        ),
        ("pkg:generic/https://u:S3C?token=S c@h/p", "pkg:generic/https://***:***@***"),
        (f"{_PURL}token=S\u2000S3C&b=\u2001", f"{_PURL}token=***&b=\u2001"),
        (f"{_PURL}token=S \u2000%26token%3DS3C R", f"{_PURL}token=***"),
        (f"{_PURL}token=S {_MARKS}S3C&b=1", f"{_PURL}token=***&b=1"),
        (
            f"{_PURL}https://S3C.=&token=S%0Afoo://S3C&b=@h/?token=&a=1",
            f"{_PURL}https://***:***@h/?token=***&a=1",
        ),
    ],
    ids=[
        *("query", "fragment", "user-information", "space", "decoded", "each-space"),
        "url-before",
    ],
)
def test_a_text_after_a_purl_value_is_read_by_every_rule(
    text: str, masked: str
) -> None:
    """What follows the value is masked as a text of its own first, and then is
    the value's to the next ``&`` or ``#``."""
    assert masked_given_path(text) == masked
    assert masked_given_path(masked) == masked


def test_a_text_is_read_a_bounded_number_of_times() -> None:
    """The last reading is what is shown, settled or not."""
    text = f"{_PURL}token=S3C https://h/p?page=1&token=S3C"
    with patch.object(_mask, "_MASK_PASSES", 1):
        assert masked_given_path(text) == f"{_PURL}token=***&token=***"


@pytest.mark.parametrize("password", ["S3C&RET", "S3C&amp;RET", "#S3CRET", "a&b#c&d"])
@pytest.mark.parametrize("before", ["x ", "x, y ", "", "https://k.example/ "])
def test_a_value_runs_over_the_user_information_of_a_url_in_it(
    before: str, password: str
) -> None:
    text = f"https://h.example/a?sig={before}https://u:{password}@db.example/b"
    masked = masked_given_path(text)
    assert masked == "https://h.example/a?sig=***"
    assert masked_given_path(masked) == masked


@pytest.mark.parametrize(
    "rest", ["&b=1", "&b=c@d", "#part"], ids=["parameter", "at-later", "fragment"]
)
def test_a_value_ends_where_it_did_when_its_url_has_no_user_information(
    rest: str,
) -> None:
    text = f"https://h.example/a?sig=x https://db.example/b{rest}"
    assert masked_given_path(text) == f"https://h.example/a?sig=***{rest}"


def test_a_value_with_two_secrets_inside_its_url_is_masked_once() -> None:
    """A secret parameter inside the user information is in the value."""
    text = "'https://h.example/a?sig=https://u:S&token=T@db.example/' b"
    assert masked_given_path(text) == "'https://h.example/a?sig=***' b"
    assert masked_given_path(text, line=True) == "'https://h.example/a?sig=***' b"
    text = "https://h.example/a?sig=https://u:S#sig=&b=3C@"
    assert masked_given_path(text) == "https://h.example/a?sig=***"


@pytest.mark.parametrize(
    ("value", "masked"),
    [
        ("download_url=https://u:a@S3C&RET@db.example/", "download_url=***"),
        ("vcs_url=git+ssh://u:S3C@h/xfoo://u:S3C&RET@h/a&b=1", "vcs_url=***&b=1"),
        ("token=S3C https://u:S3C&RET@db.example/&b=1", "token=***&b=1"),
        # A subpath after a secret value is hidden with it.
        ("token=S3C https://u:#S3CRET@db.example/b#sub", "token=***"),
        ("token=S https://u:S&x@h/ https://u:S&x@h/&b=1", "token=***&b=1"),
    ],
    ids=["ampersand", "glued", "white-space", "hash", "twice"],
)
def test_a_purl_value_runs_over_the_user_information_of_a_url_in_it(
    value: str, masked: str
) -> None:
    assert masked_given_path(_PURL + value) == _PURL + masked


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        ("https://h/x;sid=S3C?token=S3C;RET", "https://h/x;sid=***"),
        ("https://h/x;a=1?token=S3C;RET&b=1", "https://h/x;a=1?token=***&b=1"),
        ("https://h/x;a=1?b=2;c=3", "https://h/x;a=1?b=2;c=3"),
        ("https://h/x;sid=S3C?b=2;c=3", "https://h/x;sid=***;c=3"),
        (
            "https://h;sid=S3C https://u:S3C@h2/x?token=S3C;RET&b=1",
            "https://***:***@***&b=1",
        ),
    ],
    ids=["in-a-secret", "in-another", "no-secret", "secret-alone", "after-an-at"],
)
def test_a_value_runs_over_a_semicolon_when_it_ends_in_a_secret(
    text: str, masked: str
) -> None:
    """A query after a path parameter opens a secret that runs over ``;``."""
    assert masked_given_path(text) == masked
