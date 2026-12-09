# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the detector reads in a URL-typed value
(:mod:`pitloom.core.url_masking._hits`): scp-style addresses, nested
queries, PURL qualifiers at each decode depth, PEP 508 requirements, and
each view's time on adversarial 1 MiB texts.

See also: test_url_masking_detect.py (the detector) and
test_url_masking_tokens.py (token shapes) in this folder.
"""

from __future__ import annotations

import sys
from collections.abc import Callable

import pytest

from pitloom.core.url_masking import find_url_credentials, masked_given_path
from pitloom.core.url_masking._urls import find_urls
from tests._linear_time import assert_ends_in_budget, assert_linear_time
from tests.core.url_masking._probe_corpus import PLANTED, encoded, marks


@pytest.mark.parametrize(
    "text",
    ["alice:S3CRET@host.example:o/r", "pkg:pypi/x@1#alice:S3CRET@host.example:o/r"],
    ids=["value", "purl-subpath"],
)
@pytest.mark.parametrize("scp", [True, False], ids=["scp", "no-scp"])
def test_an_scp_address_is_looked_for_only_when_asked(text: str, scp: bool) -> None:
    found = find_url_credentials(text, scp=scp)
    assert [(f.kind, f.shown) for f in found] == (
        [("scp", "***:***@host.example:o/r")] if scp else []
    )


@pytest.mark.parametrize(
    "text",
    ["a:S3CRET@cc:d b:T0KEN@ee:f", "x a:S3CRET@cc:d"],
    ids=["two-words", "sentence"],
)
def test_text_holding_scp_addresses_is_no_address(text: str) -> None:
    """Only a value with no white space is an address (one after a comma
    is: test_url_masking_detect.py)."""
    assert not find_url_credentials(text)


@pytest.mark.parametrize(
    ("text", "kinds"),
    [
        (marks(15), []),
        (marks(16), []),
        (marks(17), ["nesting"]),
        ("https://h/x?code=1" + "?q=1" * 16, ["weak"]),
        ("https://h/x?token=1" + "?q=1" * 16, ["secret"]),
        ("https://h/x?code=1" + "?q=1" * 17, ["nesting"]),
        ("https://h/?n=" + encoded("/x?code=1" + "?q=1" * 16, 1), ["weak"]),
    ],
    ids=["15", "16", "17", "weak-16", "secret-16", "weak-17", "decoded-weak-16"],
)
def test_a_value_nested_over_sixteen_marks_is_found(
    text: str, kinds: list[str]
) -> None:
    """A value holding 16 ``?`` is read as its name says; 17 is nesting."""
    assert [f.kind for f in find_url_credentials(text)] == kinds


_PURL = "pkg:generic/x?checksum=sha256:ab&download_url="


@pytest.mark.parametrize(
    ("value", "kinds"),
    [
        (encoded("https://u:S3CRET@h.example/x", 0), ["secret"]),
        (encoded("https://u:S3CRET@h.example/x", 1), ["secret"]),
        (encoded("https://u:S3CRET@h.example/x", 5), ["secret"]),
        (encoded("https://u:S3CRET@h.example/x", 6), ["nesting"]),
        (encoded('https://h.example/x"?token=T0KEN', 1), ["secret"]),
        (encoded("https://h.example/x?a=1", 5), []),
    ],
    ids=["plain", "once", "five", "six", "field-reading", "clean"],
)
def test_a_purl_qualifier_is_read_at_every_decode_depth(
    value: str, kinds: list[str]
) -> None:
    """A qualifier value is read as written and after each of five decodes,
    as one URL when it is one (a quote does not end it); one still encoded
    after the fifth is nesting, shown as its key only."""
    found = find_url_credentials(_PURL + value)
    assert [f.kind for f in found] == kinds
    assert not any(s in f.shown for f in found for s in PLANTED)
    if kinds == ["nesting"]:
        assert found[0].shown == "download_url=***"


@pytest.mark.parametrize("prefix", ["pkg", "PKG", "Pkg"])
def test_a_purl_is_known_in_any_case(prefix: str) -> None:
    text = f"{prefix}:generic/x?u=" + encoded("https://u:S3CRET@h.example/x", 1)
    assert [f.kind for f in find_url_credentials(text)] == ["secret"]
    assert "S3CRET" not in masked_given_path(text)


#: Requirement strings, each a whole value, with a credential in the URL of
#: its direct reference.
_REQUIREMENTS = [
    "n @ https://u:S3CRET@h.example/x.whl",
    "n@https://u:S3CRET@h.example/x.whl",
    "n.a-b_c @ https://u:S3CRET@h.example/x.whl",
    "n[a,b] @ https://u:S3CRET@h.example/x.whl",
    "n [a] @ https://u:S3CRET@h.example/x.whl",
    "n  @  git+ssh://u:S3CRET@h.example/r",
    'n @ https://h.example/x.whl?token=T0KEN ; python_version>"3"',
    "n @ https://o'brien:S3CRET@h.example/x.whl",
    "n @ https://u:S3CRET@h.example/x.whl,",
    "n @ s3:/u:S3CRET@h.example/x",
]


@pytest.mark.parametrize("text", _REQUIREMENTS)
def test_a_requirement_with_a_credential_in_its_url_is_refused(text: str) -> None:
    """A value that is one requirement (extras, no space around ``@``, a
    marker, a quote in the user information, a trailing comma, a scheme
    after one ``/``) is refused, and neither a finding nor the masker shows
    the credential."""
    found = find_url_credentials(text)
    assert any(not f.weak for f in found), text
    shown = masked_given_path(text) + "".join(f.shown for f in found)
    assert not any(secret in shown for secret in PLANTED), text


@pytest.mark.parametrize(
    ("text", "kinds"),
    [
        (" \tpkg:g/x@1?u=https://u:S3CRET@h/x\n", ["secret"]),
        ("  alice:S3CRET@host:repo ", ["scp"]),
        ("\nhttps://u:S3CRET@h/x ", ["secret"]),
        ("n @ https://h/x?token=S3CRET #c", ["secret"]),
        ("n @ https://h/x;token=S3CRET", ["secret"]),
        ("pkg:g/x@1?download_url=https://h/x?a=1&token=S3CRET", ["secret"]),
        ("pkg:g/x@1?download_url=https://h/x#token=S3CRET", ["secret"]),
        ("pkg:g/x@1?password=S3CRET", ["secret"]),
        ("pkg:g/x@1?code=abc", ["weak"]),
        ("pkg:g/x@1?token=", []),
        ("pkg:g/x@1?u=%20https://u:S3CRET@h/x", ["secret"]),
        ("https://h/x see https://u:S3CRET@h2/y", ["secret"]),
        ("alice:S3CRET@host:o/r trailing", []),
        ("see https://u:S3CRET@h/x", []),
    ],
    ids=[
        *("space-purl", "space-scp", "space-url", "requirement-comment"),
        *("requirement-semicolon", "qualifier-token", "subpath-token"),
        *("qualifier-password", "qualifier-weak", "qualifier-empty"),
        *("decoded-space", "url-then-words", "scp-then-words", "words-then-url"),
    ],
)
def test_a_value_is_read_whole_whatever_surrounds_or_splits_it(
    text: str, kinds: list[str]
) -> None:
    """White space around a value (decoded too), a requirement's comment
    and a PURL qualifier named like a secret (written plainly, as its own
    pair, or in the fragment of a URL value) do not hide a credential; a
    qualifier named like a secret shows its key only. A value starting with
    a URL is read whole, white space and later URLs included; an scp-style
    address followed by words, or words before a URL, is prose."""
    found = find_url_credentials(text)
    assert [f.kind for f in found] == kinds
    assert [f.weak for f in found] == [kind == "weak" for kind in kinds]
    assert not any("S3CRET" in f.shown for f in found)


_GHP = "ghp_T0KEN" + "aB3" * 10 + "x"
_SCP = "alice:S3CRET@host:o/r"


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("https://h/x?next=https://u:S3CRET@h2/y", "secret"),
        (f"https://h/x?next={_SCP}", "scp"),
        (f"https://h/x?a=1&next={_SCP}#f", "scp"),
        (f"https://h/x?next={_GHP}", "token"),
        ("pkg:g/x?u=https://u:S3CRET@h2/y", "secret"),
        (f"pkg:g/x?vcs_url={_SCP}", "scp"),
        (f"pkg:g/x?note={_GHP}", "token"),
        (f"pkg:g/x?u=https://h/x?next={_SCP}", "scp"),
        ("pkg:pypi/x@1?a=b#sub/https://u:S3CRET@h", "secret"),
        ("pkg:pypi/x@1#sub/https://u:S3CRET@h", "secret"),
        ("pkg:pypi/x@1?a=b#u:S3CRET@h:x", "scp"),
        (f"pkg:pypi/x@1#sub/{_GHP}", "token"),
        ("pkg:pypi/x@1#" + encoded("sub/https://u:S3CRET@h", 2), "secret"),
        ("pkg:pypi/x@1#" + encoded("https://u:S3CRET@h", 6), "nesting"),
        ("pkg:pypi/x@1#%20u:S3CRET@h:x", "scp"),
    ],
    ids=[
        *("url-url", "url-scp", "url-scp-mid", "url-token"),
        *("purl-url", "purl-scp", "purl-token", "purl-url-scp"),
        *("subpath-url", "subpath-bare", "subpath-scp", "subpath-token"),
        *("subpath-encoded", "subpath-nesting", "subpath-decoded-space"),
    ],
)
def test_a_nested_value_is_read_in_every_container(text: str, kind: str) -> None:
    """A URL, an scp-style address or a token nested in a URL's query, a
    PURL qualifier or a PURL subpath (as written or encoded) is found, and
    the masker hides it. An scp-style address in a subpath is found twice,
    by two views of it: after a ``#`` in the last qualifier and in the
    subpath, or as written after a ``%`` and decoded."""
    found = find_url_credentials(text)
    twice = kind == "scp" and text.startswith("pkg:") and "#" in text
    assert [f.kind for f in found] == [kind] * (2 if twice else 1)
    assert "S3CRET" not in masked_given_path(text)
    assert _GHP[4:] not in masked_given_path(text)
    assert not any("S3CRET" in f.shown or _GHP[4:] in f.shown for f in found)


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("' pkg:g/x?password=S3CRET'", [("secret", "password=***")]),
        (f"'pkg:x/y#{_GHP}'", [("token", "ghp_***")]),
        (f" 'pkg:x/y#{_GHP}' ", [("token", "ghp_***")]),
        ("'https://u:S3CRET@h/x'", [("secret", "https://***:***@h/x")]),
        ("'alice:S3CRET@host:o/r '", [("scp", "***:***@host:o/r")]),
        ("'alice:S3CRET@host:o/r x'", []),
        # White space ``urllib`` keeps at the start, and nothing else.
        ("\u00a0\u00a0", []),
    ],
    ids=[
        *("space-inside-start", "no-space", "space-outside"),
        *("url", "space-inside-end", "scp-then-word", "white-space-only"),
    ],
)
def test_one_enclosing_pair_is_not_part_of_the_value(
    text: str, found: list[tuple[str, str]]
) -> None:
    """One pair of quotes and the white space inside or outside it are not
    part of a value: its first and last characters are read, no more."""
    assert [(f.kind, f.shown) for f in find_url_credentials(text)] == found


@pytest.mark.parametrize(
    "text",
    [
        "urn:x https://u:S3CRET@h/x",
        "src/a b/https:/u:S3CRET@h/x",
        "pkg:g/x?note=see%20https%3A%2F%2Fu%3AS3CRET%40h",
        "pkg:pypi/x@1#sub/x",
    ],
    ids=["urn", "file-key", "qualifier-prose", "clean-subpath"],
)
def test_a_url_inside_a_value_of_no_kind_is_not_read(text: str) -> None:
    """Accepted by the whole-value ruling: a URL after the first word of a
    value that is no URL, requirement, scp-style address or PURL, or inside
    a PURL qualifier value that is prose, is not found."""
    assert not find_url_credentials(text)


def _measured() -> bool:
    """Whether a coverage tracer runs (``sys.settrace``, or coverage's
    ``sys.monitoring`` core, the default on Python 3.14), which slows the
    scanners' loops many times over."""
    if sys.gettrace() is not None:
        return True
    coverage = sys.modules.get("coverage")
    return coverage is not None and coverage.Coverage.current() is not None


_COVERED = _measured()
#: A secret at each decode depth to five, then one deeper: every round of
#: the masker shows one, so what is still encoded is hidden.
_DECOYS = "".join(f"p{depth}={encoded('/x?token=1', depth)}&" for depth in range(1, 7))
#: A character outside the Basic Multilingual Plane: a text holding one is
#: stored with four bytes a character, so a compare of two equal texts in C
#: takes four times as long (:data:`_FIRST_AT`).
_WIDE = "\U0001f600"
#: Each adversarial shape, at about *n* characters. Every shape that once
#: found a quadratic scan is kept (white space for the requirement pattern,
#: ``,a:b@cc:d`` scp runs, many ``?``, one-slash schemes, a deep PURL).
_SHAPES: dict[str, Callable[[int], str]] = {
    "late-scheme": lambda n: "a" * n + "://",
    "late-at": lambda n: "https://u:" + "a" * n + "@",
    "wide": lambda n: "s3:/" * (n // 8) + "ab:\\" * (n // 8),
    "many-marks": lambda n: "https://h/x?q=" + "1?" * (n // 2),
    "many-secrets": lambda n: f"https://h/{_WIDE}?" + "token=a&" * (n // 8),
    "purl-deep": lambda n: "pkg:generic/x?u=" + "%25" * (n // 3),
    "purl-many": lambda n: "pkg:generic/x?" + "u=https%3A%2F%2F&" * (n // 17),
    "tokens": lambda n: "ghp_" * (n // 8) + "hf_" + "a" * (n // 2),
    "references": lambda n: "@a:/" * (n // 8) + "@ " * (n // 4) + " " * (n // 4),
    "scp": lambda n: ",a:b@cc:d" * (n // 18) + "a:b@" * (n // 8) + "a:" * (n // 4),
    "scp-value": lambda n: "a:b@cc:" + "d" * n,
    "requirement": lambda n: "n" * (n // 3) + " @ " + "@ " * (n // 6) + "[" * (n // 3),
    "requirement-space": lambda n: "a" + " " * n + "x",
    "requirement-bracket": lambda n: "a" + " " * (n // 2) + "[" + " " * (n // 2),
    "requirement-extras": lambda n: "a [" + "x " * (n // 2),
    "subpath": lambda n: "pkg:x/y#" + "s3:/" * (n // 8) + "a:b@" * (n // 8),
    "query-scp": lambda n: "https://h/x?" + "a=b:c@d:e&" * (n // 10),
    "format": lambda n: "\u200b" * (n // 2) + "https://u:p@h" + "\ufeff" * (n // 2),
    "enclosed": lambda n: "<" * (n // 2) + "https://h" + ">" * (n // 2),
    "semicolons": lambda n: "https://h/x?token=" + ";" * n + "&a=1",
    "path-parameters": lambda n: f"https://h/{_WIDE}" + ";sid=a" * (n // 6),
    "tabs": lambda n: "https://u:" + "\t" * (n // 2) + "@" + "\t@" * (n // 4),
    "openai": lambda n: "sk-proj-" + "a" * n + "T3BlbkFJ",
    "embedded": lambda n: "urn:x:" + "s3:/a" * (n // 5),
    "query-deep": lambda n: "https://h/x?n=" + "%25" * (n // 3),
    "query-many": lambda n: "https://h/x?" + "u=https%3A%2F%2F&" * (n // 17),
    "query-nested": lambda n: "https://h/?n=" + "https%3A%2F%2Fh%2F%3Fn%3D" * (n // 25),
    "fragment-deep": lambda n: "https://h/x#" + "%253F%253D" * (n // 10),
    "break-password": lambda n: "https://u:?" + "a" * n + "@h" + "?x@" * (n // 3),
    "query-relative": lambda n: "https://h/?n=" + "%2Fx%3Ftoken%3D" * (n // 15),
    "decoded-values": lambda n: (
        "https://h/?" + "".join(f"a=%2Fx{i}%3Ftoken%3D1&" for i in range(n // 26))
    ),
    "userinfo-urls": lambda n: (
        "urn:x:" + "".join(f"https://u{i}:p@h/{'b' * 200}:" for i in range(n // 215))
    ),
    "query-marks": lambda n: "https://h/?n=" + "%3Fq%3D1" * (n // 8),
    "deep-segments": lambda n: "https://h/?" + "a=%25252525252541&" * (n // 18),
    "decoys": lambda n: "https://h/?" + _DECOYS * (n // len(_DECOYS)),
    "scheme-marks": lambda n: "a://?" * (n // 5),
    "ats": lambda n: "x://" + "@" * n,
    "closers": lambda n: "https://h/" + ")" * n,
    "spaced-userinfo": lambda n: "https://" + "u:p " * (n // 4),
    "digits-scheme": lambda n: "1" * n + "://",
    "query-words": lambda n: "https://h?" + "token" * (n // 5),
}


#: Each view of a text: the detector (a value, a PURL qualifier, an
#: identifier) and the masker (a value, a line).
_VIEWS: tuple[Callable[[str], object], ...] = (
    find_urls,
    find_url_credentials,
    lambda text: find_url_credentials("pkg:x/y?u=" + text),
    lambda text: find_url_credentials(text, embedded=True),
    masked_given_path,
    lambda text: masked_given_path(text, line=True),
)


def _views(text: str) -> None:
    for view in _VIEWS:
        view(text)


#: The first size of the short text, and the most it grows to.
_FIRST = 1 << 10
_LAST = 1 << 20
#: The (shape, view index) pairs whose short text starts larger, where a
#: step in C once quadratic was too small a share at a few KiB to lift the
#: ratio over the bound: the identifier view compared, per hit, two equal
#: views as long as the text (6.8 s at 1 MiB, 1.5 s without *embedded*;
#: seen from 64 KiB of four-byte characters on). On many decoded values
#: the detector masked the whole text once per value (9.2 s at 16 KiB,
#: 149 s at 64 KiB), then, that fixed, searched the text once per value
#: (13.9 to 14.8 s at 1 MiB; seen from 64 KiB on).
_FIRST_AT = {
    ("many-secrets", 3): 1 << 16,
    ("path-parameters", 3): 1 << 16,
    ("decoded-values", 1): 1 << 16,
}
#: The (shape, view index) pairs whose scan is in C and stays under the
#: floor even at 1 MiB: their check is only that the 16 MiB run takes under
#: 320 ms; every other pair must be timed (tests/_linear_time.py).
_UNDER_THE_FLOOR = frozenset(
    {
        ("late-scheme", 0),
        ("requirement-space", 1),
        ("requirement-space", 2),
        ("requirement-bracket", 1),
        ("requirement-bracket", 2),
        ("requirement-extras", 2),
    }
)


@pytest.mark.parametrize("name", list(_SHAPES), ids=list(_SHAPES))
def test_each_view_is_linear(name: str) -> None:
    """For each view, 16 times the text takes about 16 times as long,
    never 256 (a quadratic scan), the short text sized by the clock from
    1 KiB up, or 64 KiB (:data:`_FIRST_AT`; tests/_linear_time.py)."""
    for index, view in enumerate(_VIEWS):
        floor_ok = (name, index) in _UNDER_THE_FLOOR
        first = _FIRST_AT.get((name, index), _FIRST)
        assert_linear_time(view, _SHAPES[name], _LAST, first=first, floor_ok=floor_ok)


@pytest.mark.skipif(_COVERED, reason="a coverage tracer slows the scan many times")
@pytest.mark.parametrize(
    "name",
    ["requirement-space", "scp", "query-many", "query-nested"],
)
def test_a_mebibyte_ends_in_seconds(name: str) -> None:
    """The two shapes that once took minutes, and the decoded query values,
    at 1 MiB, end within the one hang budget (tests/_linear_time.py). The
    budget only guards a hang, so a slow runner never fails it; how the time
    grows is checked by ``test_each_view_is_linear``'s ratio."""
    text = _SHAPES[name](1 << 20)
    assert_ends_in_budget(lambda: _views(text))
