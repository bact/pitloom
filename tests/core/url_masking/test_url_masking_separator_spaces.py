# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""White space in the separator of a URL, which no URL parser drops: the
detector and the masker read what follows as that URL's, and nothing else.

See also: test_url_masking_spaces.py (a tab or a line break).
"""

from __future__ import annotations

from urllib.parse import quote

import pytest

from pitloom.core.url_masking import find_url_credentials, masked_given_path
from tests._linear_time import assert_linear_time

pytestmark = pytest.mark.platform  # the time taken depends on the OS

_S = "Zq7SECRETab12"
_FOUND = {
    "space": f"https:/ /u:{_S}@h.example/x",
    "after-colon": f"https: //u:{_S}@h.example/x",
    "no-break": f"https:/\u00a0/u:{_S}@h.example/x",
    "backslashes": f"https:\\ \\u:{_S}@h.example/x",
    "user-only": f"https:/ /{_S}@h.example/x",
    "git": f"git+ssh:/ /u:{_S}@h.example/x",
    "digits": "https:/ /u:13579@h.example/x",
    "phrase": f"https:/ /u:{_S} b@h.example/x",
    "slash": f"https:/ /u:{_S}/b@h.example/x",
    "other-scheme": f"db:/ /u:{_S}@h.example/x",
    "query": f"https: //h.example/x?token={_S}",
    "query-no-path": f"https: //h.example?token={_S} a@b",
}
#: Read alike when a tab, a line break or a format character is in it too.
_FOUND |= {
    "break-in-user": f"https:/ /us\ner:{_S}@h.example/x",
    "escaped-break": rf"https:/ /us\ner:{_S}@h.example/x",
    "break-in-pair": f"db:/ /u:\n{_S}@h.example/x",
    "break-after-digits": f"https:/ /u:12\n{_S}@h.example/x",
    "format-in-separator": f"https:/ \u200b/u:{_S}@h.example/x",
    "format-in-scheme": f"ht\u200btps:/ /{_S}@h.example/x",
    "glued": f"see-https:/ /{_S}@h.example/x",
    "glued-dot": f"my.https:/ /{_S}@h.example/x",
    "two": f"https:/\t/u:{_S}@h.example/x https:/ /u:{_S}@h.example/x",
    "later-word": f"see https: //u:{_S}@h.example/x",
}
_NOT_FOUND = {
    "drive": "C:/ /u:b@h",
    "no-credential": "https: //h.example/x",
    "one-slash": "a: / b@h",
    "word": "Team: // Ann (@ann)",
    "two-words": "Lead: / / Ann @ Foo",
    "word-pair": "Team: // Ann B:c@h",
    "pair-apart": "db: //ann:b @h",
    "mail-after": "https: //h.example/x, mail a@b",
    "text": "https: // h.example (at: ann@b)",
    "port": "https: //h.example:80 (@ann)",
    "port-comma": "https: //h.example:80, Ann (@b)",
    "note": "https: // Note: mail @ann",
    "apart": "https: // ann @ann",
    "empty": "https: //@h",
}


#: Of an id with one of these, a line about it shows nothing at all.
_IN_ID = {key: text for key, text in _FOUND.items() if key not in ("phrase", "slash")}


@pytest.mark.parametrize("text", _IN_ID.values(), ids=_IN_ID)
def test_the_id_made_of_it_is_masked(text: str) -> None:
    """An element's id holds a name percent-encoded, after its own start."""
    made = f"https://spdx.example/m#AIPackage-{quote(text, safe=':@')}-1"
    shown = masked_given_path(made, line=True)
    assert _S not in shown and "13579" not in shown


@pytest.mark.parametrize("line", [False, True], ids=["path", "line"])
@pytest.mark.parametrize("text", _FOUND.values(), ids=_FOUND)
def test_a_credential_is_found_and_masked(text: str, line: bool) -> None:
    assert find_url_credentials(text)
    shown = masked_given_path(f"URL={text}", line=line)
    assert _S not in shown and "13579" not in shown and "***" in shown


@pytest.mark.parametrize("text", _NOT_FOUND.values(), ids=_NOT_FOUND)
def test_a_text_with_none_stays_as_it_is(text: str) -> None:
    assert not find_url_credentials(text)
    assert masked_given_path(text) == text
    assert masked_given_path(text, line=True) == text


@pytest.mark.parametrize(
    "part", ["https:/ /", "a: ", "https:/ /b:", ": / / ", "https:/ /\t\t", r"a:/ /\t"]
)
def test_the_time_is_linear(part: str) -> None:
    def read(text: str) -> None:
        find_url_credentials(text, embedded=True)
        masked_given_path(text, line=True, free_params=True)

    assert_linear_time(read, lambda size: part * (size // len(part)) + "@", 50_000)
