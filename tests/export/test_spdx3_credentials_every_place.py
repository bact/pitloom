# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An access token in any string of an SBOM is told of, whatever stands beside
it, and no line shows it: the whole check, over random texts in each kind of place.

See also: test_spdx3_credentials_own_tokens.py (the places one by one).
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from typing import Any

import pytest

from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.unshown import UNSHOWN
from pitloom.export._spdx3_credentials import (
    check_graph_credentials,
    find_graph_credentials,
)
from tests.core.url_masking._probe_corpus import TOKENS

_TOKENS = [prefix + body for prefix, (body, _) in TOKENS.items()]
#: What Pitloom writes in place of a credential.
_MASKED = (
    "https://***:***@h.org/x",
    "https://h.org/?token=***",
    "https://h.org/x#sig=***",
    "git+ssh://***:***@h/x",
    "ghp_***",
)
_URL = "https://u:Pw4Sx9Kq@h.org/x"
_BESIDE = (
    *_MASKED,
    *("see", "1.0", "MIT", "(", "C:\\x", "pkg:pypi/a@1", "https://h.org/p"),
    *("https://h.org/x?code=abc", _URL),
)
#: What stands between two parts: nothing that is of a word, so that a token
#: stands as written.
_BETWEEN = ("\n", "\r\n", "\t", " ", "\u200b", "\\n", "\\u200b", "\u2028", ", ")
_TEXT = "simplelicensing_licenseText"
_LICENCE = {"type": "simplelicensing_SimpleLicensingText"}


def _conflict(**data: Any) -> dict[str, str]:
    candidates = [{"source": "a", "value": "1"}, {"source": "b", "value": "2"}]
    record = {"field": "version", "candidate": candidates, "kind": "conflict", **data}
    statement = json.dumps({"schema": SCHEMA_BASE + "conflict/1", **record})
    return {"type": "Annotation", "statement": statement}


def _keyed(field: dict[str, Any]) -> dict[str, str]:
    statement = json.dumps({"schema": SCHEMA_BASE + "fields/1", "field": field})
    return {"type": "Annotation", "statement": statement}


def _statement(text: str, key: str) -> dict[str, str]:
    return _keyed({"version": [{"source": "a", key: text}]})


_PLACES: dict[str, Callable[[str], dict[str, Any]]] = {
    "name": lambda text: {"type": "software_Package", "name": text},
    "file-name": lambda text: {"type": "software_File", "name": text},
    "description": lambda text: {"description": text},
    "comment": lambda text: {"comment": text},
    "provenance": lambda text: {"comment": f"Metadata provenance/1: version: {text}"},
    "provenance-old": lambda text: {"comment": f"Metadata provenance: version: {text}"},
    "note": lambda text: _statement(text, "note"),
    "value": lambda text: _statement(text, "value"),
    "key": lambda text: _keyed({text: 1}),
    "key-within": lambda text: _keyed({"version": [{"source": "a", text: "1"}]}),
    "other-statement": lambda text: {"type": "Annotation", "statement": text},
    "licence-text": lambda text: {**_LICENCE, "name": "n", _TEXT: text},
    "licence-name": lambda text: {**_LICENCE, "name": text, _TEXT: f"y\n{text}"},
    "expression": lambda text: {"simplelicensing_licenseExpression": text},
    "version": lambda text: {"software_packageVersion": text},
    "url-field": lambda text: {"software_homePage": text},
    "purl": lambda text: {"software_packageUrl": text},
    "identifier": lambda text: {"externalIdentifier": [{"identifier": text}]},
    "unknown-field": lambda text: {"x": [{"y": text}]},
    "id": lambda text: {"spdxId": text, "description": text},
    "under-key": lambda text: {"x": {text: text}},
    "conflict": lambda text: _conflict(element=text),
    "conflict-used": lambda text: _conflict(used=text),
}


def _texts(seed: int, number: int) -> list[str]:
    """Random texts of one or two tokens among other parts, a mask in most."""
    rand = random.Random(seed)  # nosec B311 - a test's texts
    texts = []
    for _ in range(number):
        parts = rand.choices(_TOKENS, k=rand.choice((1, 1, 2)))
        parts += rand.choices(_BESIDE, k=rand.randint(0, 3))
        parts += rand.choices(_MASKED, k=rand.randint(0, 1))
        rand.shuffle(parts)
        ends = rand.choices(("", *_BETWEEN), k=1)
        between = [*rand.choices(_BETWEEN, k=len(parts) - 1), *ends]
        texts.append("".join(map("".join, zip(parts, between, strict=True))))
    return texts


#: The start and the end of each token after its prefix.
_ENDS = {end for body, _ in TOKENS.values() for end in (body[:12], body[-12:])}


def _refused(graph: list[dict[str, Any]], every: bool, *accepted: str) -> bool:
    policy = CredentialPolicy(refuse=True, accepted=frozenset(accepted))
    try:
        check_graph_credentials(graph, policy, every_string=every)
    except ValueError:
        return True
    return False


@pytest.mark.parametrize("every", [False, True], ids=["own", "given"])
@pytest.mark.parametrize("place", _PLACES)
def test_a_token_is_told_of_whatever_stands_beside_it(
    place: str, every: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """Refused, or a line in the warn mode, which shows none of it; not once its
    value is accepted, which accepts no other."""
    other = "sha256:0123456789abcdef"
    for text in _texts(seed=20270101, number=40):
        graph = [{"spdxId": "urn:0", **_PLACES[place](text)}]
        assert _refused(graph, every, other), ascii(text)
        caplog.clear()
        check_graph_credentials(graph, CredentialPolicy(), every_string=every)
        assert "holds a credential" in caplog.text, ascii(text)
        assert not [end for end in _ENDS if end in caplog.text], ascii(text)
        found = find_graph_credentials(graph, every_string=every)
        assert not _refused(graph, every, *(one.fingerprint for one in found))


@pytest.mark.parametrize("mask", _MASKED[:2], ids=["user", "parameter"])
@pytest.mark.parametrize(
    "token",
    [f"for docs\nghp_{'aB3' * 12}\nmore", f"ghp_aB\\u200b3{'aB3' * 11}"],
    ids=["line", "escaped"],
)
@pytest.mark.parametrize("place", ["description", "comment", "note", "licence-text"])
def test_a_token_beside_a_mask_is_told_of(
    place: str, token: str, mask: str, caplog: pytest.LogCaptureFixture
) -> None:
    """The mask alone is no credential; a token the text holds too is one."""
    alone, both = f"see {mask} for docs", f"see {mask} {token}"
    assert not _refused([_PLACES[place](alone)], False)
    assert not caplog.records
    assert _refused([_PLACES[place](both)], False)
    (record,) = caplog.records
    assert record.getMessage().startswith("URL=ghp_***: holds a credential ")


@pytest.mark.parametrize("token", _TOKENS)
@pytest.mark.parametrize("place", ["name", "id", "under-key"])
def test_no_line_shows_a_token_after_a_dropped_character(
    place: str, token: str, caplog: pytest.LogCaptureFixture
) -> None:
    """One with a body of a few characters too, beside one that is masked."""
    text = f"https://***:***@h.org/x\u200b{token}, ghp_{'aB3' * 12}"
    graph = [{"spdxId": "urn:0", **_PLACES[place](text)}]
    check_graph_credentials(graph, CredentialPolicy())
    assert "holds a credential" in caplog.text
    assert not [end for end in _ENDS if end in caplog.text]


@pytest.mark.parametrize(
    "element",
    [
        {"spdxId": "ssh://git@h.org/o\u200bAKIAT2KENABCDEFGHIJK", "y": _URL},
        {"spdxId": "urn:0", "x": {"AKIAT2KENABCDEFGHIJK\u200bssh://git@h.org/o": _URL}},
    ],
    ids=["id", "key"],
)
def test_the_place_of_another_value_shows_no_token(
    element: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    """An account name is not masked, so its address goes on to the token."""
    check_graph_credentials([element], CredentialPolicy())
    assert "https://***:***@h.org/x: holds a credential" in caplog.text
    assert UNSHOWN in caplog.text
    assert "T2KENABC" not in caplog.text


@pytest.mark.parametrize("every", [False, True], ids=["own", "given"])
@pytest.mark.parametrize("place", _PLACES)
def test_a_text_of_masks_alone_is_not_told_of(
    place: str, every: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """As in an SBOM merged again."""
    rand = random.Random(20270101)  # nosec B311 - a test's texts
    for _ in range(20):
        text = " ".join(("see", *rand.choices(_MASKED, k=3), "x"))
        graph = [{"spdxId": "urn:0", **_PLACES[place](text)}]
        assert not _refused(graph, every), ascii(text)
    assert not caplog.records
