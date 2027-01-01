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

import gc
import itertools
import json
import time
from collections.abc import Callable, Iterator
from unittest import mock

import pytest

from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import (
    _statements,
    check_graph_credentials,
    find_graph_credentials,
)
from pitloom.export._spdx3_credentials._fields import KeyPath
from pitloom.export._spdx3_credentials._places import At, Pointers, json_nodes
from pitloom.export._spdx3_credentials._statements import statement_values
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


def _seconds(run: Callable[[], object], times: int) -> float:
    """The least processor time of three goes of *times* runs: a busy machine
    makes it no longer."""
    spent = []
    for _ in range(3):
        started = time.process_time()
        for _ in range(times):
            run()
        spent.append(time.process_time() - started)
    return min(spent)


@pytest.fixture(name="uncollected")
def _uncollected() -> Iterator[None]:
    """The garbage collector paused: its share grows with the heap."""
    collecting = gc.isenabled()
    gc.disable()
    yield
    if collecting:
        gc.enable()


def _growth(make: Callable[[int], Callable[[], object]], n: int) -> float:
    """How many times as long a run of four times the size *n* takes. The
    short run is repeated until the clock, whose step is 16 ms on Windows,
    can time it."""
    short, times = make(n), 1
    while (base := _seconds(short, times)) < 0.1:
        times *= 2
    return _seconds(make(4 * n), times) / base


def _assert_grows_linearly(make: Callable[[int], Callable[[], object]], n: int) -> None:
    """Four times the size takes at most six times as long in one of three
    tries: a loaded machine slows a run now and then, and a quadratic run
    takes 11 to 17 times as long in each."""
    assert any(_growth(make, n) <= 6 for _ in range(3))


@pytest.mark.usefixtures("uncollected")
@pytest.mark.parametrize("part", [":", ":1a"])
def test_an_unreadable_statement_of_colons_is_checked_in_linear_time(part: str) -> None:
    def make(n: int) -> Callable[[], object]:
        text = (
            f'{{"schema": "{SCHEMA_BASE}fields/1", "field": "https://u{part * n}@h/x"'
        )
        element = {"contentType": "application/json", "statement": text}
        return lambda: check_graph_credentials([element], CredentialPolicy())

    _assert_grows_linearly(make, 4_000)


@pytest.mark.usefixtures("uncollected")
def test_strings_under_one_long_key_are_read_in_linear_time() -> None:
    def make(n: int) -> Callable[[], object]:
        data = {"schema": SCHEMA_BASE + "enrichment/1", "k." * (8 * n): ["v"] * n}
        text = json.dumps(data)
        return lambda: list(statement_values(text, At(None, "statement")))

    _assert_grows_linearly(make, 500)


@pytest.mark.usefixtures("uncollected")
def test_the_pointers_of_deep_places_are_made_in_linear_time() -> None:
    def make(n: int) -> Callable[[], object]:
        above = At(None, "statement")
        for _ in range(n):
            above = At(above, "k")
        places = [At(above, str(at)) for at in range(n)]

        def run() -> None:
            pointers = Pointers()
            for place in places:
                pointers.text(place)

        return run

    _assert_grows_linearly(make, 2_000)


@pytest.mark.usefixtures("uncollected")
def test_a_deep_statement_is_read_in_linear_time() -> None:
    """As many strings as levels above them. Decoded here: the depth the JSON
    reader takes differs between versions."""

    def make(n: int) -> Callable[[], object]:
        node: object = [{"value": "v"} for _ in range(n)]
        for _ in range(n):
            node = {"k": node}
        decoded = ({"schema": SCHEMA_BASE + "run/1", "a": node}, list[object]())

        def run() -> None:
            with mock.patch.object(_statements, "read_statement", return_value=decoded):
                assert len(list(statement_values("", At(None, "statement")))) > n

        return run

    _assert_grows_linearly(make, 1_000)


def test_a_key_is_masked_once_for_all_the_findings_under_it() -> None:
    """The masking of a long key, not of every key again for each finding."""

    def run(text: str) -> None:
        element = {"contentType": "application/json", "statement": text}
        assert find_graph_credentials([element])

    assert_linear_time(run, _many_under_one_key, 4_000)


def test_a_path_keeps_its_first_prose_key_and_its_last_name() -> None:
    path = KeyPath()
    for key in ("license", "description", "0"):
        path = path.below(key)
    assert (path.prose, path.last) == ("license", "description")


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
