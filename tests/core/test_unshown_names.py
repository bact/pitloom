# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A name a line shows holds no credential but the masks in it, over names made
at random of the parts of a URL and a Package URL.

See also: tests/id_registry/test_credentials_registry_names.py,
tests/core/url_masking/test_url_masking_value_ends.py.
"""

from __future__ import annotations

import random
import re
from urllib.parse import quote

import pytest

from pitloom.core.unshown import UNSHOWN, key_shown
from pitloom.core.url_masking import holds_url_credentials, masked_given_path

#: The two parts of a made-up secret, none of which any other part holds.
_SECRET, _REST = "Qz7mA", "deUp1"
_DIGEST = "sha256:" + "ab" * 32
_STARTS = ("https://", "foo://", "git+ssh://")
_USERS = (
    *("", "", "***:***@", f"u:{_SECRET}@", f"u:{_SECRET}&{_REST}@"),
    *(f"u:a@{_SECRET}@", f"u:#{_SECRET}@"),
)
_HOSTS = ("h.example", "h.example:8080", "3com.example")
_PATHS = ("", "/p", "/p@1.0", "/@s/p@v2", "/a:b", f"/p@{_DIGEST}", "/o/r.git@v1.0")
_QUERIES = (
    *("", "?q=1", "?token=***", f"?token={_SECRET}", f"?a=1&sig={_SECRET}&b=2"),
    *(f"#secret={_SECRET}", f";sid={_SECRET}", f"?token={_SECRET};{_REST}"),
)
_PURLS = (
    *("pkg:pypi/x@1.0 ", "pkg:npm/%40s/x@1.0 ", "pkg:pypi/x@1.0?download_url="),
    f"pkg:generic/x?vcs_url=git%2Bssh://u:{_SECRET}@h.example/",
)
#: A mask: a user information, its marks percent-encoded or not, or a value
#: with its ``=``.
_MASK_RE = re.compile(r"\*{3}(?::|%3A)\*{3}(?:@|%40)|=?\*{3}")
#: What may follow a Package URL: a value of a secret, ended or not.
_VALUES = (
    *(f"?token={_SECRET} ", f"?token={_SECRET}\n", f"?token={_SECRET} x&b="),
    *(f"/https://u:{_SECRET}?token={_SECRET} x@", f"?sig={_SECRET} a://h#sig={_REST} "),
)
_GLUE = (" ", ", ", "\n", "#", "?next=", "&b=", "/", " and ")


def _url(rng: random.Random) -> str:
    url = "".join(map(rng.choice, (_STARTS, _USERS, _HOSTS, _PATHS, _QUERIES)))
    kind = rng.randrange(8)
    if kind == 0:
        return quote(url, safe="/:*")
    if kind > 2:
        return url
    return rng.choice(_PURLS) + (quote(url, safe="*") if kind == 1 else url)


def _name(rng: random.Random) -> str:
    parts = (rng.choice(_GLUE) + _url(rng) for _ in range(rng.randint(1, 3)))
    return "".join(parts).strip(" ,&/#")


def _no_masks(shown: str) -> str:
    return _MASK_RE.sub("", shown)


@pytest.mark.parametrize("seed", range(4))
def test_a_shown_name_holds_no_credential_but_its_masks(seed: int) -> None:
    rng = random.Random(seed)
    shown = {name: key_shown(name) for name in (_name(rng) for _ in range(1_500))}
    left = {
        name: text
        for name, text in shown.items()
        if text != UNSHOWN
        and (
            holds_url_credentials(_no_masks(text), account=True, embedded=True)
            or _SECRET in text
            or _REST in text
        )
    }
    assert not left
    # The names are of every kind: masked, shown as they are, and not shown.
    assert sum("***" in text for text in shown.values()) > 1_000
    assert sum(name == text for name, text in shown.items()) > 10
    assert sum(text == UNSHOWN for text in shown.values()) > 10


@pytest.mark.parametrize("seed", range(4))
def test_a_path_holds_no_secret_once_masked(seed: int) -> None:
    """Nor does a second masking find one more, in names of Package URLs with
    text after them."""
    rng = random.Random(seed)
    names = ["pkg:pypi/x@1.0" + rng.choice(_VALUES) + _name(rng) for _ in range(1_000)]
    masked = {name: masked_given_path(name) for name in names}
    assert not {
        name: text
        for name, text in masked.items()
        if _SECRET in text or _REST in text or masked_given_path(text) != text
    }
    assert sum("***" in text for text in masked.values()) > 900


@pytest.mark.parametrize(
    "name",
    [
        f"foo://bob:{_SECRET}/{_REST}@v2?token=***",
        f"foo://bob:{_SECRET}/{_REST}/x@1.0?token=***",
        f"see foo://bob:{_SECRET}/{_REST}@{_DIGEST}?token=***",
    ],
    ids=["version", "deeper", "digest"],
)
def test_a_password_with_a_slash_beside_a_mask_is_not_shown(name: str) -> None:
    assert key_shown(name) == UNSHOWN


@pytest.mark.parametrize(
    "name",
    [
        "https://h.example:8080/p@1.0?token=***",
        "https://h.example/a:b/p@1.0?token=***",
        f"oci://h.example:5000/p/q@{_DIGEST}?token=***",
        "https://***:***@h.example:80/p@1.0",
        "file:///C:/p@1.0?token=***",
        "see // note: x/p@1.0?token=***",
    ],
    ids=["port", "colon-in-path", "digest", "mask-and-port", "drive", "two-words"],
)
def test_a_name_with_a_port_or_a_colon_in_its_path_is_shown(name: str) -> None:
    assert key_shown(name) == name
