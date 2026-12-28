# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.url_masking._loose` (a user information
written loosely) and :mod:`pitloom.core.url_masking._split_tokens` (a token
with a tab or line break in it).

See also: test_url_masking_userinfo.py and test_url_masking_linear_time.py
(the time on long texts) in this folder.
"""

from __future__ import annotations

import pytest

from pitloom.core.url_masking import (
    find_url_credentials,
    masked_given_path,
    sanitize_url,
)
from pitloom.core.url_masking._loose import loose_urls, mask_loose, mask_no_port
from pitloom.log_masking import masked_text
from tests._linear_time import assert_linear_time

_BODY = "a1B2c3D4e5" * 3 + "a1B2c3"

#: A text with a password, and what a message shows of it.
_LOOSE = {
    "no-slash": ("https:u:S3CRET@h/x", "https:***:***@h/x"),
    "no-slash-one-word": ("https:S3CRET@h.example/x", "https:***:***@h.example/x"),
    "no-slash-prefix": ("see git+https:u:S3CRET@h", "see git+https:***:***@h"),
    "no-slash-ssh": ("ssh:u:S3CRET@h", "ssh:***:***@h"),
    "no-slash-upper": ("HTTPS:u:S3CRET@h", "HTTPS:***:***@h"),
    "no-slash-space": ("https:u:S3C RET@h", "https:***:***@h"),
    "one-slash": ("https:/u:S3C RET@h/x", "https:/***:***@h/x"),
    "space": ("https://u:S3C RET@h/x y", "https://***:***@h/x y"),
    "phrase": ("https://u:a b c S3CRET@h", "https://***:***@h"),
    "space-digits-first": ("https://u:12ab S3CRET@h", "https://***:***@h"),
    "space-dotted-user": ("https://a.b:S3C RET@h", "https://***:***@h"),
    "space-second-at": ("https://u:S3C RET@S3CRET@h/x", "https://***:***@h/x"),
    "slash": ("https://u:S3C/RET@h.org/x", "https://***:***@h.org/x"),
    "slash-address": ("https://u:S3C/RET@10.0.0.1/x", "https://***:***@10.0.0.1/x"),
    "slash-punycode": ("https://u:S3C/RET@h.xn--p1ai", "https://***:***@h.xn--p1ai"),
    "holds-port": ("https://u:Support24/S3C@h.org", "https://***:***@h.org"),
    "starts-dollar": ("https://u:$3cret/S3C@h.org", "https://***:***@h.org"),
    "starts-star": ("https://u:*ab/S3C@h.org", "https://***:***@h.org"),
    "starts-escape": ("https://u:%40pw%21 S3C@h.org", "https://***:***@h.org"),
    "in-parentheses": ("(https://u:S3C RET@h/x)", "(https://***:***@h/x)"),
    "ipv6": ("https://u:S3C/RET@[::1]/x", "https://***:***@[::1]/x"),
    "after-escape": ("a\\nhttps://u:S3C RET@h", "a\\nhttps://***:***@h"),
    "after-colour": ("\x1b[31mhttps:u:S3CRET@h", "\x1b[31mhttps:***:***@h"),
    "after-an-ordinary-one": (
        "https://a.b:x y z https://u:S3C RET@h",
        "https://a.b:x y z https://***:***@h",
    ),
}

#: Ordinary text a rule of the module could take for a password.
_ORDINARY = {
    "port-then-address": "https://h:443 or a@b.org",
    "port-comma": "https://h:80, a@b.org",
    "port-bold": "**http://localhost:8080** by a@b.org",
    "port-range": "http://h:8000-8010 or a@b.org",
    "port-any": "http://localhost:* a@b.org",
    "port-path-version": "http://localhost:8080/x@y.org",
    "digits-then-space": "https://u:12 ab@h",
    "nothing-after-colon": "https://h: ask a@b.org",
    "port-word": "http://h:PORT or a@b.org",
    "port-word-lower": "http://h:port or a@b.org",
    "port-name": "http://h:MY_PORT or a@b.org",
    "port-number": "http://h:port_number/ a@b.org",
    "port-in-parentheses": "http://h:(port) ask a@b.org",
    "port-in-brackets": "http://h:[port]/ ask a@b.org",
    "port-dots": "http://h:... ask a@b.org",
    "port-pattern": "http://h:\\d+ a@b.org",
    "port-width": "http://h:%05d/ a@b.org",
    "port-default": "http://h:${PORT:-8080} a@b.org",
    "port-shell": "http://h:$(PORT)/ a@b.org",
    "port-camel": "http://h:httpPort/ a@b.org",
    "port-partly-x": "http://h:80xx a@b.org",
    "repository-and-branch": "git+ssh://alias:o/r.git@feature.branch",
    "port-x": "http://h:XXXX/ a@b.org",
    "port-variable": "http://h:$port a@b.org",
    "port-braces": "http://h:${port} a@b.org",
    "port-angle": "http://h:<port> a@b.org",
    "port-percent": "http://%s:%d/ a@b.org",
    "port-percent-name": "http://%(h)s:%(p)s/ a@b.org",
    "port-windows": "http://%H%:%P% a@b.org",
    "host-and-path": "https://github.com:owner/repo@v1.example",
    "localhost-and-path": "https://localhost:owner/repo@h.org",
    "alias-and-path": "git+ssh://gitlab:group/repo.git@v1.2",
    "host-and-digest": "https://registry:latest/app@sha256:abc",
    "dotted-host-and-words": "https://example.org:see README or a@b.org",
    "host-and-words": "https://myhost:beta is down now, ask a@b.org",
    "ssh-account": "ssh:git@github.com:o/r",
    "scheme-then-address": "https: a@b.org",
    "scheme-then-line": "http, https:\na@b.org",
    "package-version": "http:parser@2.9 http:server@v1",
    "port-mapping": "http:80@balancer http:80@b.org",
    "quoted-apart": "'https:','a@b.org'",
    "quoted-space": "'https://u:a' b@h",
    "line-break": "https://u:pw9\nmail a@b.org",
    "other-scheme": "docker://image:tag a@b.org",
    "glued-scheme": "xhttps:u:p@h",
    "no-host": "https://u:S3C RET@ x",
    "path-colon": "https://h/a:b c@d",
}


@pytest.mark.parametrize("case", sorted(_LOOSE))
def test_a_loose_user_information_is_masked_and_found(case: str) -> None:
    """The masker hides what the detector finds, and leaves a masked text
    as it is."""
    text, shown = _LOOSE[case]
    assert masked_text(text) == shown
    assert masked_given_path(text) == shown
    assert {f.kind for f in find_url_credentials(text, embedded=True)} == {"secret"}
    assert masked_text(shown) == shown


@pytest.mark.parametrize("case", sorted(_ORDINARY))
def test_ordinary_text_is_left_as_it_is(case: str) -> None:
    """A port, its placeholder or a path is no password to this rule."""
    text = _ORDINARY[case]
    assert mask_loose(text) == text
    assert not loose_urls(text)


def test_a_password_in_an_encoded_id_is_masked() -> None:
    """An id made of a name that is a URL with no scheme encodes its ``/``."""
    text = "https://spdx.org/d/%2F%2Fu:S3CRET@h%2Fx-1#P"
    assert masked_text(text) == "https://spdx.org/d/%2F%2F***:***@h%2Fx-1#P"
    plain = "https://spdx.org/d/%2F%2Fh:80%2Fx@1"
    assert masked_text(plain) == plain


def test_a_loose_url_ends_at_white_space_after_its_host() -> None:
    """Each URL is cut out of its text, whole."""
    text = "a https://u:S3C RET@h/x b https:v:PW@g."
    assert loose_urls(text) == ["https://u:S3C RET@h/x", "https:v:PW@g."]


@pytest.mark.parametrize(
    ("url", "shown"),
    [
        ("https://u:S3CRET/o/r", "https://u:***/o/r"),
        ("git+https://u:S3CRET", "git+https://u:***"),
        ("git+ssh://git:S3CRET/o/r", "git+ssh://git:***/o/r"),
        ("https://u:80S3CRET/x", "https://u:***/x"),
        ("https://u:S3CRET?a=b", "https://u:***?a=b"),
        ("https://u:80,S3CRET/x", "https://u:***/x"),
        ("https://u:Support2024/x", "https://u:***/x"),
        ("https://u:$3cret/x", "https://u:***/x"),
        ("https://u:%40S3C%21/x", "https://u:***/x"),
        ("https://u:20240115/x", "https://u:***/x"),
        ("https://u:S3C RET/x", "https://u:***/x"),
        ("https:/u:S3CRET/x", "https:/u:***/x"),
        ("https:u:S3CRET/x", "https:u:***/x"),
        ("https://h:8080/x", "https://h:8080/x"),
        ("see https://h:v2/x", "see https://h:v2/x"),
        ("https://h:8080", "https://h:8080"),
        ("https://h:PORT/x", "https://h:PORT/x"),
        ("https://h:{port}/x", "https://h:{port}/x"),
        ("https://h:/x", "https://h:/x"),
        ("https://h::/x", "https://h::/x"),
        ("https://h/a:b", "https://h/a:b"),
        ("docker://image:tag", "docker://image:tag"),
        ("https://u:***/x", "https://u:***/x"),
    ],
)
def test_a_password_without_its_host_is_masked_in_a_url(url: str, shown: str) -> None:
    """A text that is one URL: after the ``:`` of an authority with no ``@``
    stands a port, or a password whose ``@host`` was left out."""
    assert mask_no_port(url) == shown
    assert sanitize_url(url) == shown


@pytest.mark.parametrize("space", ["\t", "\n", "\r\n", "\\t", "\\\\n"], ids=ascii)
@pytest.mark.parametrize("at", [1, 9, 34], ids=["prefix", "start", "end"])
def test_a_split_token_is_masked(space: str, at: int) -> None:
    """A tab or line break inside a token, raw or as an escape, hides no
    part of it; the text around stays."""
    token = f"ghp_{_BODY}"
    text = f"x {token[:at]}{space}{token[at:]} y"
    assert masked_text(text) == "x ghp_*** y"


@pytest.mark.parametrize(
    "text",
    [
        "hf_model\nabcdefghijklmnopqrst\nabcdefghijklmn",
        "ghp_\tcolumn\tsecond\tthird",
        "g\thp_short",
        f"ghp_\t{'a' * 36}",
    ],
    ids=["words-of-one-kind", "table", "short", "one-kind"],
)
def test_words_a_break_parts_are_no_token(text: str) -> None:
    """Words of one kind of character, or too short, are not joined."""
    assert masked_text(text) == text


def test_a_whole_token_before_a_line_break_keeps_the_next_word() -> None:
    """The line after a token is not part of it."""
    assert masked_text(f"ghp_{_BODY}\nNext a1") == "ghp_***\nNext a1"


def test_a_token_of_more_parts_than_a_slip_makes_is_text() -> None:
    """Three breaks are read inside a token, four are not."""
    parts = [_BODY[i : i + 8] for i in range(0, 36, 8)]
    assert masked_text("ghp_" + "\t".join(parts[:4]) + "x9Yz") == "ghp_***"
    text = "ghp_" + "\t".join(parts)
    assert masked_text(text) == text


def test_each_split_token_of_a_text_is_masked() -> None:
    """One right after another, or after a prefix that starts none."""
    split = f"ghp_{_BODY[:7]}\t{_BODY[7:]}"
    assert masked_text(f"{split}\t{split}") == "ghp_***\tghp_***"
    assert masked_text(f"npm_x\n{split}") == "npm_x\nghp_***"


def test_a_line_break_ends_a_loose_url_for_the_detector_too() -> None:
    """It drops tabs and line breaks elsewhere; here the masker reads them."""
    assert not find_url_credentials("http, https:\na@b.org", embedded=True)


@pytest.mark.parametrize("piece", ["(https:b:c@d)", "https://u:p/x@h.org,"])
def test_the_detector_reads_many_loose_urls_in_linear_time(piece: str) -> None:
    """Each URL of one long word ends where the next starts."""
    assert_linear_time(
        lambda text: find_url_credentials(text, embedded=True),
        lambda size: piece * (size // len(piece)),
        8_000,
    )
