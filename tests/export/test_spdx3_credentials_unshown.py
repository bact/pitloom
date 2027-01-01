# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A line that says a value holds a credential never shows it, also where the
detector finds what the masker of a line does not mask.

See also: test_spdx3_credentials_quoted.py (a credential in a statement).
"""

from __future__ import annotations

import itertools
from collections.abc import Callable
from typing import Any
from urllib.parse import quote

import pytest

from pitloom.core.credential_policy import CredentialPolicy, fingerprint
from pitloom.core.shown_address import shown_address
from pitloom.core.unshown import UNSHOWN, raw_start
from pitloom.export._spdx3_credentials import check_graph_credentials
from pitloom.export._spdx3_credentials._unshown import shown_or_hidden
from pitloom.logging_config import configure_logging
from pitloom.messages.url_credentials import registry_key_credentials_error

_S = "Zq7SECRETab12"
_SPACES = ("", " ", "\n", "\u200b", r"\u000b")
_TAILS = ("x", "y" * 400)  # an id that is cut too
_USERS = (_S, f"u:{_S}", f"us\ner:{_S}", f"u:\n{_S}", f"u :{_S}", f"u\u200b:{_S}")
_SCHEMES = ("https", "db", "C", "ht\u200btps", "see-https")
_POLICIES: dict[str, Callable[[str], CredentialPolicy]] = {
    "warn": lambda _value: CredentialPolicy(),
    "refuse": lambda _value: CredentialPolicy(refuse=True),
    "accept": lambda value: CredentialPolicy(accepted=frozenset({fingerprint(value)})),
}


def _graph(value: str) -> list[dict[str, Any]]:
    made = f"https://spdx.example/m#AIPackage-{quote(value, safe=':@')}-1"
    return [
        {"type": "SpdxDocument", "spdxId": "https://spdx.example/m"},
        {"type": "ai_AIPackage", "spdxId": made, "name": value},
    ]


@pytest.mark.parametrize("policy", _POLICIES)
@pytest.mark.parametrize("scheme", _SCHEMES)
def test_no_line_shows_the_credential(
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    scheme: str,
    policy: str,
) -> None:
    configure_logging()
    said = 0
    for first, second, user, tail in itertools.product(
        _SPACES[:2], _SPACES, _USERS, _TAILS
    ):
        value = f"{scheme}:{first}/{second}/{user}@h.example/{tail}"
        try:
            check_graph_credentials(_graph(value), _POLICIES[policy](value))
        except ValueError as exc:
            assert _S not in str(exc)
        printed = capsys.readouterr().err + caplog.text
        said += "[credentials-unsafe/" in printed
        assert _S not in "".join(printed.split()), ascii(value)
        caplog.clear()
    assert said > 40  # not vacuous


@pytest.mark.parametrize(
    ("text", "value", "shown"),
    [
        ("https://***:***@h/x", f"https://u:{_S}@h/x", "https://***:***@h/x"),
        ("https://h/m#a", f"https://u:{_S}@h/x", "https://h/m#a"),
        (f"C:/\u200b/\tu :{_S}@h", f"C:/\u200b/\tu :{_S}@h", UNSHOWN),
        (f"/f/C:~1 ~1a :{_S}@h", f"C:/ /a :{_S}@h", UNSHOWN),
        (f"m#a-C:%252F%2520%252Fa%2520:{_S}@h", f"C:/ /a :{_S}@h", UNSHOWN),
        (f"m#a-https:%2F%2Fu%20:{_S}@h/yy...", f"https://u :{_S}@h/yyyy", UNSHOWN),
        (f"db:/\\ \u200b{_S}@h", "another value", UNSHOWN),
        (f"m#a-db: /\\u000b/ u:{_S}@h/yy...", f"db: /\\u000b/ u:{_S}@h/yyyy", UNSHOWN),
        (f"m#x{_S}", _S, UNSHOWN),
        ("m#a-pkg:a/b?x=https://***:***@h", f"pkg:a/b?x=https://u:{_S}@h", None),
        ("m#a-pkg:a/b?x=https://h?token=***", f"pkg:a/b?x=https://h?token={_S}", None),
        (f"m#a-pkg:a/b?x=http:/ /u :{_S}@h", f"pkg:a/b?x=http:/ /u :{_S}@h", UNSHOWN),
        (f"a:{_S}", f"b:{_S}@h:o/r", f"a:{_S}"),
    ],
    ids=(
        "masked no-credential whole pointer encoded-twice cut found-again"
        " cut-unmasked no-at nested nested-query nested-left other"
    ).split(),
)
def test_a_text_is_hidden_when_masking_leaves_it(
    text: str, value: str, shown: str | None
) -> None:
    start = raw_start(value, shown_address(value))
    assert shown_or_hidden(text, start, value) == (shown or text)


@pytest.mark.parametrize(
    ("key", "shown"),
    [
        (f"https://u:{_S}@h/x", "https://***:***@h/x"),
        (f"https:/ /u :{_S}%40h.example/x", UNSHOWN),
        (f"C://u:{_S} b@h/x", UNSHOWN),
    ],
    ids=["masked", "encoded-at", "drive"],
)
def test_a_registry_line_hides_a_key_masking_leaves(key: str, shown: str) -> None:
    assert f"URL={shown}:" in str(registry_key_credentials_error(key))
