# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests that :func:`pitloom.core.url_masking.masked_given_path` masks an
adversarial text, as a path and as a line, in time linear in its length.

See also: test_url_masking_given_path.py (what a given path or line shows)
in this folder.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from pitloom.core.url_masking import masked_given_path
from tests._linear_time import (
    FACTOR,
    RATIO_BOUND,
    assert_linear_time,
    settled_ratio,
)

#: Each adversarial text, of about *n* characters.
_ADVERSARIAL: dict[str, Callable[[int], str]] = {
    "long-query": lambda n: "https://" + "a" * n + "?" + "x=1&" * (n // 4),
    "long-camel-name": lambda n: "https://h/?" + "aB" * (n // 2) + "=1",
    "windows-ats": lambda n: "https:\\" + "@\\" * (n // 3),
    "long-name": lambda n: "https:/" + "?" + "a" * n,
    "many-urls": lambda n: "'ab:/=" * (n // 6),
    "scheme-run": lambda n: "a1" * (n // 2),
    "glued-urls": lambda n: "https://" * (n // 8),
    "windows-no-at": lambda n: "ab:\\a " * (n // 6),
    "windows-no-slash": lambda n: "ab:\\a" * (n // 5) + " @",
    "url-in-values": lambda n: "https://h/?token=ab:/" * (n // 20),
    "one-at-at-the-end": lambda n: "ab:/" * (n // 4) + "@",
    "escaped-quotes": lambda n: "'ab:/\\'" * (n // 7),
    "values-over-slashes": lambda n: "https:\\h" + "?token=a/b&c@d" * (n // 14),
    "secret-slash-chain": lambda n: "'https:/" + "#sig=/'@" * (n // 8),
    "secret-space-chain": lambda n: "'hx:/" + "&token= '@" * (n // 10),
    "skipped-stops": lambda n: "ab:/?a=?token=" * (n // 14) + "&/x@",
    "quote-tails": lambda n: "'ab:/" + "x'." * (n // 3),
    "escape-runs": lambda n: "\\t" * (n // 2),
    "escaped-near-tokens": lambda n: ("\\x1bglpat-" + "Ab1" * 6) * (n // 28),
    "scheme-separators": lambda n: "Bearer" + "\\t" * (n // 2) + "!",
    "scheme-short-runs": lambda n: "bearer abc\\t" * (n // 12),
    "scheme-long-run": lambda n: "Bearer " + "aB3" * (n // 3),
    "header-runs": lambda n: "Authorization: Bearer x " * (n // 24),
    "header-gaps": lambda n: "authorization" + " " * n + "x",
    "scheme-pct20-chain": lambda n: "Bearer%20x." * (n // 11),
    "basic-pct20-chain": lambda n: "Basic%20QQ==." * (n // 13),
    "header-pct20-chain": lambda n: "Authorization=x%20a." * (n // 20),
    "word-pct20-chain": lambda n: "a.Bearer%20" * (n // 11),
    "ansi-raw": lambda n: "\x1b[33m" * (n // 5),
    "ansi-escaped": lambda n: "\\x1b[33m" * (n // 8),
    "ansi-escaped-twice": lambda n: "\\\\x1b[33m" * (n // 9),
    "ansi-long-params": lambda n: ("\x1b[" + "1;" * 8 + "m") * (n // 19),
    "m-run": lambda n: "m" * n,
    "digit-m-run": lambda n: "1m" * (n // 2),
    "no-scheme": lambda n: "=//a:b" * (n // 6),
    "no-scheme-break": lambda n: "=//a:?" * (n // 6),
    "cut-password": lambda n: "//u:a'" * (n // 6),
    "ansi-token-prefix": lambda n: ("\x1b[1mghp_" + "a" * 20) * (n // 30),
    "secret-header": lambda n: "X-Api-Key: " * (n // 11),
    "secret-header-no-space": lambda n: "X-Api-Key:" * (n // 10),
    "secret-header-scheme": lambda n: "X-Api-Key: Bearer " * (n // 18),
    "header-name-run": lambda n: "X-A-" * (n // 4) + ":",
    "dash-colon": lambda n: "a-b:" * (n // 4),
    "cookie-pairs-one": lambda n: "Cookie: " + "a=b; " * (n // 5),
    "cookie-headers": lambda n: "Cookie: a=b; " * (n // 13),
    "set-cookie-headers": lambda n: "Set-Cookie: a=b; Path=/; " * (n // 25),
    "cookie-quoted-pairs": lambda n: 'Cookie: "' + "a=b " * (n // 4),
    "json-cookie-keys": lambda n: '{"Cookie": "' * (n // 12),
    "header-lf": lambda n: "Authorization: Bearer\n" * (n // 22),
    "header-lf-run": lambda n: "Authorization: Bearer" + "\n" * n + "x:",
    "header-escaped-lf": lambda n: "Authorization: Bearer\\n" * (n // 23),
    "scheme-lf-letters": lambda n: "Bearer\n" + "a" * n,
    "bearer-quote": lambda n: "Bearer '" * (n // 8),
    "header-quote": lambda n: "Authorization: Bearer '" * (n // 23),
    "scp-ats": lambda n: "a:b" + "@b" * (n // 2),
    "scp-ats-repeat": lambda n: "a:b@" * (n // 4),
    "scp-ats-host": lambda n: "a:" + "b@" * (n // 2) + "h:",
    "scp-at-run": lambda n: "a:" + "@" * n + "h:",
    "scp-at-colons": lambda n: "a:@" * (n // 3),
    "header-word-breaks": lambda n: "Authorization: abc" + "\n " * (n // 2) + "x",
    "header-word-lf": lambda n: "Authorization: sk-live-x1\nmore " * (n // 30),
    "header-cr-runs": lambda n: "Authorization: Bearer\r" * (n // 22),
    "header-unicode-breaks": lambda n: "Authorization: Bearer" + "\u2028" * n,
    "header-indented-name": lambda n: "Authorization: Bearer\n" + " " * n + "X:",
    "header-indented-names": lambda n: "Authorization: x\n  X-A: " * (n // 24),
    "header-ansi": lambda n: "Authorization: Bearer " + "\x1b[1m" * (n // 4),
    "bearer-ansi-colon": lambda n: "Bearer \x1b[38:5:1m" * (n // 18),
    "triple-quotes": lambda n: '\\\\\\"X-Api-Key\\\\\\": ' * (n // 22),
    "header-pairs": lambda n: '("X-Api-Key", ' * (n // 14),
    "authorization-pairs": lambda n: '("Authorization", ' * (n // 18),
    "pair-gap": lambda n: '"X-Api-Key",' + " " * n + "x",
    "cookie-quoted-open": lambda n: "Cookie: " + 'a="b ' * (n // 5),
    "cookie-quote-run": lambda n: 'Cookie: a="' + "b " * (n // 2),
    "empty-values-lines": lambda n: "https://h/x" + "?token=\n" * (n // 8),
    "empty-value-spaces": lambda n: "https://h/x?token=" + " " * n + "x",
    "loose-spaces": lambda n: "https://u:a " * (n // 12),
    "loose-slashes": lambda n: "https://u:b/" * (n // 12),
    "loose-no-slash": lambda n: "https:a:b" * (n // 9),
    "loose-ats": lambda n: "https://u:a " + "@b " * (n // 3),
    "loose-one-word": lambda n: "https:" + "a" * n,
    "split-token-heads": lambda n: "ghp_\t" * (n // 5),
    "split-token-body": lambda n: ("g\\thp_" + "a1\t" * 200) * (n // 607),
    "purl-values": lambda n: "pkg:a/b?token=x\n" * (n // 16),
    "purl-values-closed": lambda n: "pkg:a/b?token=x&b=c\n" * (n // 20),
    "purl-marks": lambda n: "pkg:a/b" + "?q=1&token=x" * (n // 12) + "\n",
    "urls-in-a-value": lambda n: "https://h/?sig=" + "https://u " * (n // 10) + "&@",
    "userinfo-in-values": lambda n: "https://h/?sig=x https://u:S&x@d/ " * (n // 34),
    "purl-amps": lambda n: "pkg:a/b?" + "u=https://u:a@S&x@h&" * (n // 20),
    "purl-held": lambda n: "pkg:a/b?" + "https://u=&token=x a://u:S&" * (n // 27) + "@",
    "purl-runs-on": lambda n: (
        "pkg:a/b?token=x https://u:" + "S&x@h ab://u:" * (n // 13)
    ),
    "query-in-path-parameters": lambda n: "https://h/" + ";a=1?token=S" * (n // 12),
    "empty-value-spaces-lines": lambda n: "https://h/x" + "&token= \t\n" * (n // 10),
}


@pytest.mark.parametrize(
    ("ratios", "passes"),
    [
        ([RATIO_BOUND + 1, 64.0], True),
        ([RATIO_BOUND + 1, RATIO_BOUND + 6, 64.0], True),
        ([FACTOR * FACTOR, 64.0], False),
        ([RATIO_BOUND + 1, RATIO_BOUND + 6, RATIO_BOUND + 8, 64.0], False),
    ],
    ids=["noisy-once", "noisy-twice", "quadratic", "past-the-tries"],
)
def test_a_noisy_ratio_is_measured_again_but_a_quadratic_one_fails(
    ratios: list[float], passes: bool
) -> None:
    """One slow run on a shared runner (just over the bound) must not
    fail the linear-time test, three tries over the bound still do, and a
    quadratic ratio fails without a further try."""
    queue = iter(ratios)
    assert (settled_ratio(lambda: next(queue)) < RATIO_BOUND) is passes


#: The first short size of each shape, a sixteenth of 400k characters
#: unless named here: the run of header names grows in steps of four from
#: 8k, so it is timed at about 128k on a runner four times slower than a
#: 2026 laptop, not 400k (51.8 s for its test there). Each head of a split
#: token is read to its limit, so that shape is short too.
_FIRST = {"header-name-run": 8_000, "split-token-heads": 4_000}


@pytest.mark.parametrize("line", [False, True], ids=["path", "line"])
@pytest.mark.parametrize("shape", sorted(_ADVERSARIAL))
def test_a_given_path_is_masked_in_linear_time(shape: str, line: bool) -> None:
    """Masking an adversarial text 64 times as long (16 near the size cap)
    takes about as many times as long, never the factor squared (a
    quadratic masker). The ratio, not a wall-clock bound
    (tests/_linear_time.py)."""
    make = _ADVERSARIAL[shape]
    assert_linear_time(
        lambda text: masked_given_path(text, line=line),
        make,
        400_000,
        first=_FIRST.get(shape),
    )
