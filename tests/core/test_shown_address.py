# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests of a URL or an address as a credential line shows it.

See also: tests/export/test_spdx3_credentials_quoted.py (what a line quotes of
a text). All credentials are made up.
"""

from __future__ import annotations

import time
from collections.abc import Callable

import pytest

from pitloom.core.shown_address import shown_address
from pitloom.messages import url_credentials

_FINGERPRINT = "sha256:" + "0" * 16


@pytest.mark.parametrize(
    ("url", "shown"),
    [
        # To the parameter masked.
        ("https://u:S3CRET?code=1 two@h/x", "https://u:***?code=***"),
        ("https://u:S3***S4?code=1", "https://u:***?code=***"),
        ("https://u:S3?S4&code=1", "https://u:***&code=***"),
        ("https://u:S3/S4#code=1", "https://u:***#code=***"),
        ("https://u:123456?code=1", "https://u:***?code=***"),
        ("https://u%3AS3CRET?code=1", "https://u%3A***?code=***"),
        ("https://[u:S3CRET?code=1", "https://[u:***?code=***"),
        ("//u:S3CRET?code=1", "//u:***?code=***"),
        ("a;//u:S3CRET?code=1", "a;//u:***?code=***"),
        ("https:\\\\u:S3CRET?code=1", "https:\\\\u:***?code=***"),
        # To the last "@".
        ("db://u:S3/S4@h/x?code=1", "db://u:***@h/x?code=***"),
        ("https://me@h:S3/S4@h2/x", "https://***:***@h:***"),
        # To white space, and not past the next URL.
        ("https://me@h:S3/S4 now", "https://***:***@h:*** now"),
        ("docker://a:v1 https://u:p@h", "docker://a:*** https://***:***@h"),
        ("docker://a:v1,https://h/?code=1", "docker://a:***,https://h/?code=***"),
        ("x://a:S3;code=1", "x://a:***;code=***"),
        ("x://a:S3 S4 code=1&code=2", "x://a:***&code=***"),
        ("https://a:v1 x https://u:p@h", "https://a:*** x https://***:***@h"),
        ("x://a:S3 y+z://u:p@h", "x://a:***@h"),
        ("x://a:S3 ghp_" + "a1B2" * 9, "x://a:*** ghp_***"),
        ("git+ssh://u:p@h:o/r@v1", "git+ssh://***:***@h:***"),
        ("ssh://git@h:o/r@v1?code=1", "ssh://***:***@h:***?code=***"),
        # An encoded ``@`` ends no user information, but an ``@`` may.
        ("x://a:S3%40h/x", "x://***:***"),
        ("https://u:P%40S3'S4@h.org/x", "https://***:***@h.org/x"),
        ("https://u:P%40S3", "https://***:***"),
        # An "@" after a parameter may be in its value.
        ("https://u:P%40S3@h.org?token=S4@S5", "https://***:***"),
        ("https://u:P%40S3@h.org#code=S4@S5 S6", "https://***:***"),
        ("https://u:P%40S3@h.org?a&code=S4@S5", "https://***:***"),
        ("https://u:P%40S3@h.org?a@b;code=S4@S5", "https://***:***"),
        ("https://h.org:/%40s/p?token=S4@S5", "https://***:***"),
        ("https://u:P%40S3@h.org?token=S4", "https://***:***@h.org?token=***"),
        ("https://u:P%40S3?x=1@h.org/p", "https://***:***"),
        # A drive is no user name.
        ("file:///C:/a%40b/x?token=S3", "file:///C:/a%40b/x?token=***"),
        ("https://u:P%40S3 S4/S5@h.org/x", "https://***:***@h.org/x"),
        ("https:u:P%40S3'S4@h.org/x", "https:***:***@h.org/x"),
        ("https:u:P%40S3/S4@S5@h.org/x", "https:***:***@h.org/x"),
        ("https:u:P%40S3@S4?S5@h.org/x", "https:***:***@h.org/x"),
        ("https://u:/S3:S4%40S5@h.org/x", "https://***:***@h.org/x"),
        ("https://h:80/%40a/b@1?code=1", "https://h:80/%40a/b@1?code=***"),
        ("https://u:P%40S3/S4", "https://***:***"),
        ("https://a:b%40h/x,https://u:S3@h2/y", "https://***:***,https://***:***@h2/y"),
        ("https://a:b%40h/x;https://h2/y@1", "https://***:***;https://h2/y@1"),
        ("https:u:S3@h/x,https:u:S4@h2/x", "https:***:***@h/x,https:***:***@h2/x"),
        ("ssh://git@h.org:S3CRET", "ssh://***:***@h.org:***"),
        ("db://u:P%2540S3/S4@h.org:5432/x", "db://***:***@h.org:5432/x"),
        ("https:\\\\u:P%40S3/S4@h\\x", "https:\\\\***:***@h\\x"),
        ("https://h:80/x?m=a%40b&code=1", "https://h:80/x?m=a%40b&code=***"),
        # A password with a ``:``.
        ("get u:S3!S4:S5@h.org:o/r now", "get ***:***@h.org:o/r now"),
        ("a:p@h:o/r,b:S3!S4:S5@h2:o", "***:***@h:o/***:***@h2:o"),
        # The path after an account name is no password.
        ("ssh://git@h.org:o/r", "ssh://***:***@h.org:o/r"),
        ("ssh://git@h.org:S3@h2", "ssh://***:***@h2"),
        ("ssh://S3CRET99@h.org:o/r", "ssh://***:***@h.org:***"),
        ("https://u:p@[fe80::1%25eth0]:84/x", "https://***:***@[fe80::1%25eth0]:84/x"),
        # A second user information.
        ("a:b@u:S3@h:o/r", "***:***@u:***"),
        ("a:b@u:S3 S4@h:o/r now", "***:***@u:*** now"),
        ("a:b@https:%2F%2Fu:S3", "***:***@https:***"),
        # Ports, paths of addresses, IPv6.
        ("https://h:12345?code=1", "https://h:12345?code=***"),
        ("https://h:80 and ?code=1", "https://h:80 and ?code=***"),
        ("https://h:80,https://u:p@h2", "https://h:80,https://***:***@h2"),
        ("https://h:80.", "https://h:80."),
        ("(https://h:80), x", "(https://h:80), x"),
        ("https://h:80.S3?code=1", "https://h:***?code=***"),
        ("https://a:v1,s3://b/x@c", "https://a:***,s3://b/x@c"),
        ("https://[::1]:80/?code=1", "https://[::1]:80/?code=***"),
        ("https://h/a:b", "https://h/a:b"),
        ("u:p@h:o/r and a@b.org", "***:***@h:***"),
        ("u:p@h:o/r,u:p@h2:o/r", "***:***@h:o/r,***:***@h2:o/r"),
    ],
)
def test_what_follows_a_host_and_is_no_port_is_masked(url: str, shown: str) -> None:
    assert shown_address(url) == shown


@pytest.mark.parametrize(
    "say",
    [
        lambda url: url_credentials.say_refused(url, "urn:a", "/x", _FINGERPRINT),
        lambda url: url_credentials.say_written(url, "urn:a", "/x", _FINGERPRINT),
        lambda url: url_credentials.say_accepted(url, _FINGERPRINT),
        url_credentials.say_weak,
        url_credentials.say_weak_masked,
        url_credentials.say_conflict_masked,
    ],
    ids=["refused", "written", "accepted", "weak", "weak-masked", "conflict"],
)
def test_each_line_shows_an_address_so(
    say: Callable[[str], None], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    say("https://u:S3CRET?code=1")
    (line,) = caplog.messages
    assert line.startswith("URL=https://u:***?code=***: ")


@pytest.mark.parametrize(
    "shape",
    [
        "://a:b",
        " ://a:b",
        "a:b@",
        "a:b@u:x ",
        "https://u:S/x?code=1 ",
        "x://a:b@c:/,",
        "://a:%40",
        "://a:%40 /",
    ],
)
def test_the_time_is_linear(shape: str) -> None:
    """At most six times the processor time for four times the text, the best
    of three tries."""

    def spent(size: int) -> float:
        text = shape * (size // len(shape))
        start = time.process_time()
        shown_address(text)
        return time.process_time() - start

    assert min(spent(80_000) / spent(20_000) for _ in range(3)) < 6
