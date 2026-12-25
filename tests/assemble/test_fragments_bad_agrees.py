# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment's ``agrees`` that cannot be read, or that two copies of a
record state differently, costs no more than itself.

See also: tests/core/test_agrees_left_out.py (entries that break a rule).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3._fragments_candidates import Candidates
from pitloom.core import claim as cm
from pitloom.logging_config import CODE_ATTR
from tests._merge_conflicts import (
    ELEMENT,
    Merged,
    annotation,
    claims_statement,
    document,
    element,
    merge,
)

pytestmark = [pytest.mark.platform, pytest.mark.handed_in_bad_data]

#: What a fragment may write as ``agrees``: the rule each breaks.
_UNREADABLE: dict[str, tuple[Any, str]] = {
    "basis": ([{"source": "z", "basis": "Nope"}], "value-not-in-list"),
    "key": ([{"source": "z", "x": 1}], "unknown-key"),
    "no-source": ([{"asserter": "other-party"}], "key-missing"),
    "no-object": (["z"], "entry-not-object"),
    "empty": ([], "list-empty"),
    "no-list": ("z", "list-not-array"),
}
_CLAIM = {
    "asserter": "other-party",
    "basis": "declared",
    "kind": "registry",
    "source": "PyPI",
}


def _side(version: str, agrees: Any = None) -> list[dict[str, Any]]:
    claim = dict(_CLAIM) if agrees is None else {**_CLAIM, "agrees": agrees}
    note = annotation(claims_statement(version=claim), f"N{version}")
    return [element(software_packageVersion=version), note]


def _merged(tmp_path: Path, name: str, agrees: Any = None) -> Merged:
    other = [element(software_packageVersion="2")]
    files = [("a.json", _side("1", agrees)), ("b.json", other)]
    return merge(tmp_path, document(name), files)


def _with_agrees(merged: Merged, agrees: Any) -> Merged:
    """*merged* with *agrees* on the passed-over candidate of ``b.json``."""
    old = '\\"source\\":\\"b.json\\"'
    new = '\\"agrees\\":' + json.dumps(json.dumps(agrees))[1:-1] + "," + old
    text = merged.text.replace(old, new)
    assert text != merged.text
    return merged._replace(text=text)


def _warned(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if r.levelno >= logging.WARNING
        and getattr(r, CODE_ATTR, None) == "claim-invalid/agreeing-source"
    ]


@pytest.mark.parametrize("kind", _UNREADABLE)
def test_a_claim_keeps_its_facets(
    kind: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    agrees, rule = _UNREADABLE[kind]
    record = _merged(tmp_path, "m", agrees).records[ELEMENT, "version"]
    claim = record.candidates[0].claim
    assert (claim.source and claim.source.label, claim.asserter, claim.agrees) == (
        "PyPI",
        cm.OTHER_PARTY,
        (),
    )
    (line,) = _warned(caplog)
    assert rule in line and "a.json" in line


@pytest.mark.parametrize("kind", [*_UNREADABLE, "sound"])
def test_an_earlier_record_is_joined_not_doubled(
    kind: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Also a source that agrees with a value nobody is known to state."""
    agrees = [{"source": "z"}] if kind == "sound" else _UNREADABLE[kind][0]
    first = _with_agrees(_merged(tmp_path, "m"), agrees)
    caplog.clear()
    third: list[tuple[str, list[dict[str, Any]] | Merged]] = [
        ("m.json", first),
        ("c.json", [element(software_packageVersion="3")]),
    ]
    again = merge(tmp_path, document("o"), third)  # one record, or merge raises
    record = again.records[ELEMENT, "version"]
    assert [c.claim.value for c in record.candidates] == ["1", "2", "3"]
    assert [a.source for a in record.candidates[1].claim.agrees] == (
        ["z"] if kind == "sound" else []
    )
    assert len(_warned(caplog)) == (0 if kind == "sound" else 1)


@pytest.mark.parametrize("order", [1, -1], ids=["p-first", "q-first"])
def test_a_copy_s_sound_entry_is_not_lost(
    order: int, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Of two copies, one with a sound and a bad entry, the sound entry
    stays."""
    plain = _merged(tmp_path, "m")
    bad = {"source": "z", "asserter": "ai-agent", "basis": "measured"}
    copy = _with_agrees(plain, [{"source": "y"}, bad])
    caplog.clear()
    copies = [("p.json", copy), ("q.json", plain)]
    again = merge(tmp_path, document("n"), copies[::order])
    record = again.records[ELEMENT, "version"]
    assert [a.source for a in record.candidates[1].claim.agrees] == ["y"]
    assert len(_warned(caplog)) == 1


def _candidate(
    value: str, *sources: str, stated: bool = False, fragment: str | None = "a"
) -> cm.Candidate:
    claim = cm.Claim(
        field="name",
        value=value,
        asserter=cm.ORIGINATOR if stated else None,
        agrees=tuple(cm.Agreeing(source=one) for one in sources),
    )
    return cm.Candidate(claim=claim, status=cm.PASSED_OVER, fragment=fragment)


def _agreeing(candidates: Candidates) -> list[str]:
    (only,) = candidates.found
    return [one.source for one in only.claim.agrees]


@pytest.mark.parametrize("more", [True, False], ids=["new-says-more", "alike"])
def test_the_claim_not_kept_takes_no_source_with_it(more: bool) -> None:
    candidates = Candidates("name", {})
    candidates.add(_candidate("p", "y", "w"))
    candidates.add(_candidate("p", "v", "w", stated=more))
    assert _agreeing(candidates) == ["y", "w", "v"]
    assert (candidates.found[0].claim.asserter is not None) is more


def test_a_path_at_another_depth_keeps_who_agreed() -> None:
    candidates = Candidates("name", {})
    candidates.add(_candidate("a/b/m.bin", "y"))
    own = _candidate("b/m.bin", "w")
    assert candidates.standing("b/m.bin", None, own) == 0
    assert _agreeing(candidates) == ["y", "w"]
    assert candidates.found[0].claim.value == "b/m.bin"


def test_a_value_nobody_states_keeps_who_agreed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A later merge names its fragment and keeps its sources."""
    files = [("a.json", [element(software_packageVersion="1")])]
    base = document("m", [element(software_packageVersion="9")])
    first = merge(tmp_path, base, files)
    old = '\\"value\\":\\"9\\"'
    new = '\\"agrees\\":[{\\"source\\":\\"zeta\\"}],' + old
    held = first._replace(text=first.text.replace(old, new))
    assert held.text != first.text
    third: list[tuple[str, list[dict[str, Any]] | Merged]] = [
        ("m.json", held),
        ("c.json", [element(software_packageVersion="3")]),
    ]
    record = merge(tmp_path, document("o"), third).records[ELEMENT, "version"]
    found = {c.claim.value: c.claim.agrees for c in record.candidates}
    assert found["9"] == (cm.Agreeing(source="zeta"),)
    assert not _warned(caplog)
