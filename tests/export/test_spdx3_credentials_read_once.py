# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The check of a graph for credentials reads a value that stands again and
again once, and remembers none after it.

See also: ``test_spdx3_credentials.py`` (what is found).
"""

from __future__ import annotations

from contextlib import nullcontext
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.core.claim import _string, parse_claim_string
from pitloom.core.claim._string import SegmentReader
from pitloom.core.claim.memory import forget_claim_strings
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import _find, check_graph_credentials
from pitloom.export._spdx3_credentials._find import find_graph_credentials
from pitloom.export._spdx3_credentials._hit import read_hit

_URL = "https://u:hunter2secret@h.example/a"


def _files(*urls: str) -> list[dict[str, Any]]:
    return [
        {"type": "software_File", "spdxId": f"urn:f{n}", "software_downloadLocation": u}
        for n, u in enumerate(urls)
    ]


def _reads(graph: list[dict[str, Any]], value: str) -> int:
    """How many times checking *graph* reads *value*."""
    with patch.object(_find, "read_hit", side_effect=read_hit) as reads:
        find_graph_credentials(graph)
    return [call.args[0] for call in reads.call_args_list].count(value)


def test_a_value_that_stands_again_is_read_once() -> None:
    clean = "https://h.example/a"
    assert _reads(_files(*[clean] * 50), clean) == 1


def test_nothing_is_remembered_after_the_check() -> None:
    """A value may hold a credential."""
    graph = _files(_URL)
    assert [_reads(graph, _URL), _reads(graph, _URL)] == [1, 1]


@pytest.mark.parametrize("refuse", [False, True], ids=["warned", "refused"])
def test_no_claim_string_is_remembered_after_the_check(refuse: bool) -> None:
    """A masked weak value has every string of the graph read once more."""
    claim = f"Source: {_URL} | Basis: declared"
    graph = _files(_URL, "https://h.example/a?code=***")
    graph[0]["comment"] = f"Metadata provenance/2: name: {claim}"
    forget_claim_strings()
    with patch.object(_string, "SegmentReader", side_effect=SegmentReader) as reader:
        with pytest.raises(ValueError) if refuse else nullcontext():
            check_graph_credentials(graph, CredentialPolicy(refuse=refuse))
        reads = reader.call_count
        parse_claim_string(claim, field="name")
    assert reader.call_count > reads > 0  # parsed anew


def test_only_the_last_values_are_remembered() -> None:
    size = _find._REMEMBERED_VALUES  # pylint: disable=protected-access
    urls = [f"https://h.example/{n}" for n in range(2 * size)]
    assert _reads(_files(*urls, urls[0]), urls[0]) == 2


def test_one_value_read_in_two_ways_is_read_twice() -> None:
    """The reading is part of what is remembered: the id finds a URL inside a
    text, the home page does not."""
    text = "urn:x:y"
    graph = [{"type": "software_File", "spdxId": text, "software_homePage": text}]
    assert _reads(graph, text) == 2
