# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests that the credential check of an SBOM graph
(:func:`pitloom.export._spdx3_credentials.check_graph_credentials`) reads a
long value in time linear in its length.

See also: tests/export/test_spdx3_credentials.py (what the check finds),
tests/_linear_time.py (the measurement) and
tests/core/url_masking/test_url_masking_linear_time.py (the masker alone).
"""

from __future__ import annotations

import itertools
import json
from collections.abc import Callable
from unittest import mock

import pytest

from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import (
    _statements,
    check_graph_credentials,
    find_graph_credentials,
)
from pitloom.export._spdx3_credentials._places import (
    POINTER_CHARACTERS,
    At,
    Pointers,
    json_nodes,
    pointer_text,
)
from pitloom.export._spdx3_credentials._statements import (
    statement_values,
)
from tests._linear_time import assert_linear_time

#: The time a run takes depends on the operating system's clock and
#: scheduler (tests/_linear_time.py): run on every OS.
pytestmark = pytest.mark.platform

_REFUSE = CredentialPolicy(refuse=True)

#: Each long value holding no credential: the field holding it, its text of
#: about *n* characters, and the size its short text is sized from (the
#: search starts at a sixteenth of it; tests/_linear_time.py grows it as
#: needed: the ``@`` run is fast, about 0.4 ms at 200k characters).
_LONG: dict[str, tuple[str, Callable[[int], str], int]] = {
    "url-path": ("software_homePage", lambda n: "https://h/" + "a" * n, 160_000),
    "at-space-run": ("software_homePage", lambda n: "@ " * (n // 2), 200_000),
    "id-colon-run": ("spdxId", lambda n: "urn:" + "x:" * (n // 2), 16_000),
}


@pytest.mark.parametrize("shape", sorted(_LONG))
def test_a_long_value_is_checked_in_linear_time(shape: str) -> None:
    """Checking a value sixteen times as long takes about sixteen times as
    long (a quadratic scan: 256). The ratio, not a wall-clock bound
    (tests/_linear_time.py)."""
    field, make, short = _LONG[shape]
    assert_linear_time(
        lambda text: check_graph_credentials([{field: text}], _REFUSE), make, short
    )


def _many_under_one_key(size: int) -> str:
    """A statement of about *size* characters: half of it one key, half
    values under it that each hold a credential."""
    values = [f"https://u:p{at:06}@h.example/" for at in range(size // 64)]
    data = {"schema": SCHEMA_BASE + "fields/1", "a/" * (size // 4): values}
    return json.dumps(data)


def _unreadable(value: str) -> str:
    return f'{{"schema": "{SCHEMA_BASE}fields/1", "field": "{value}"'


#: Each statement of about *n* characters whose check was once quadratic, and
#: the size its short text is sized from.
_STATEMENTS: dict[str, tuple[Callable[[int], str], int]] = {
    "long-key": (_many_under_one_key, 1_000),
    "colons": (lambda n: _unreadable("https://u" + ":" * n + "@h/x"), 4_000),
    "ports": (lambda n: _unreadable("https://u" + ":1a" * (n // 3) + "@h/x"), 8_000),
}


@pytest.mark.parametrize("shape", sorted(_STATEMENTS))
def test_a_statement_is_checked_in_linear_time(shape: str) -> None:
    make, short = _STATEMENTS[shape]

    def run(text: str) -> None:
        element = {"contentType": "application/json", "statement": text}
        check_graph_credentials([element], CredentialPolicy())

    assert_linear_time(run, make, short)


def test_a_deep_statement_is_read_in_linear_time() -> None:
    """As many strings as levels above them. Decoded here: the depth the JSON
    reader takes differs between versions."""

    def make(size: int) -> str:
        return "x" * size

    def run(text: str) -> None:
        node: object = [{"value": "v"} for _ in text]
        for _ in text:
            node = {"k": node}
        data = {"schema": SCHEMA_BASE + "run/1", "a": node}
        decoded = (data, list[object]())
        with mock.patch.object(_statements, "read_statement", return_value=decoded):
            assert len(list(statement_values("", At(None, "statement")))) > len(text)

    assert_linear_time(run, make, 2_000)


def test_the_pointers_of_deep_places_are_made_in_linear_time() -> None:
    def run(text: str) -> None:
        above = At(None, "statement")
        for _ in text:
            above = At(above, "k")
        pointers = Pointers()
        for index, _ in enumerate(text):
            assert len(pointers.text(At(above, str(index)))) <= POINTER_CHARACTERS

    assert_linear_time(run, lambda n: "x" * n, 4_000)


@pytest.mark.parametrize("key", ["k", "a/b~c", "https://u:p@h/x", "k" * 1_500])
@pytest.mark.parametrize("depth", [0, 3, 700])
def test_a_pointer_is_the_start_of_the_whole_one(key: str, depth: int) -> None:
    """Also of a second place under a parent met before."""
    above = At(None, "statement")
    for _ in range(depth):
        above = At(above, key)
    pointers = Pointers()
    for last in ("a", "b"):
        place = At(above, last)
        whole = pointer_text(place.keys(), {})
        assert pointers.text(place) == whole[:POINTER_CHARACTERS]


def test_a_key_is_masked_once_for_all_the_findings_under_it() -> None:
    """The masking of a long key, not of every key again for each finding."""

    def run(text: str) -> None:
        element = {"contentType": "application/json", "statement": text}
        assert find_graph_credentials([element])

    assert_linear_time(run, _many_under_one_key, 4_000)


def test_a_place_is_one_link_below_the_one_that_holds_it() -> None:
    """A copy of the keys above each value would be quadratic in depth."""
    top = At(None, "statement")
    places = [at for at, _ in json_nodes([{"a": ["s"]}], top)]
    assert places[0] is top and places[-1].keys() == ["statement", "0", "a", "0"]
    for above, below in itertools.pairwise(places):
        assert below.parent is above


def test_a_pointer_is_made_for_a_finding_only() -> None:
    """Masking a key costs more than reading most values: no pointer is
    written for a value that holds no credential."""
    record = {"value": "d", "source": "a.py"}
    statement = json.dumps({"schema": SCHEMA_BASE + "fields/1", "field": {"k": record}})
    element = {
        "spdxId": "urn:a",
        "contentType": "application/json",
        "statement": statement,
        "comment": "Metadata provenance/1: name: Source: x.py | Method: y",
    }
    held = {"software_homePage": "https://u:p@h.example/"}
    with mock.patch.object(Pointers, "text", autospec=True) as made:
        assert not find_graph_credentials([element] * 5, every_string=True)
        assert not made.called
        assert len(find_graph_credentials([element, held])) == made.call_count == 1
