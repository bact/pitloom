# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the Asserter-Basis pair rules inside ``agrees``.

See also: :mod:`pitloom.core.claim._check`, ``test_check.py`` (the other
rules of a claim).
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.agrees import sound_agrees


def _claim(entry: cm.Agreeing) -> cm.Claim:
    return cm.Claim(
        field="f",
        source=cm.SourceRef(label="a", kind=cm.KIND_MANIFEST),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        agrees=(cm.Agreeing(source="first"), entry),
    )


@pytest.mark.parametrize(
    ("asserter", "basis", "method", "code"),
    [
        (cm.AI_AGENT, cm.MEASURED, None, "basis-tool-only"),
        (cm.AI_AGENT, cm.DECLARED, None, "asserter-basis-pair"),
        (cm.ORIGINATOR, cm.DETECTED, None, "asserter-basis-pair"),
        (cm.SBOM_TOOL, cm.DECLARED, None, "tool-declared"),
        (cm.SBOM_TOOL, cm.MEASURED, cm.MATCHED, "tool-basis-by-method"),
        (cm.AI_AGENT, cm.INFERRED, None, None),
        (cm.SBOM_TOOL, cm.DECLARED, cm.DERIVED, None),
        (cm.SBOM_TOOL, cm.DETECTED, cm.MATCHED, None),
        (cm.ORIGINATOR, cm.DECLARED, None, None),
        (None, cm.MEASURED, None, None),
        (cm.AI_AGENT, None, None, None),
        (None, None, None, None),
    ],
)
def test_the_pair_of_an_agrees_entry(
    asserter: cm.Asserter | None,
    basis: cm.Basis | None,
    method: cm.MethodClass | None,
    code: str | None,
) -> None:
    """A refused pair is placed at its entry's ``basis``; an unset facet
    refuses nothing."""
    entry = cm.Agreeing(source="b", asserter=asserter, basis=basis, method=method)
    found = [(p.code, p.place) for p in cm.claim_problems(_claim(entry))]
    assert found == ([] if code is None else [(code, "agrees[1].basis")])


def test_only_the_bad_entries_are_left_out() -> None:
    """Also one with a blank source; a sound claim is itself."""
    good = cm.Agreeing(source="g")
    bad = cm.Agreeing(source="b", asserter=cm.AI_AGENT, basis=cm.DECLARED)
    claim = replace(_claim(bad), agrees=(bad, good, cm.Agreeing(source=" ")))
    sound, broken = sound_agrees(claim)
    assert sound == replace(claim, agrees=(good,))
    assert [p.code for p in broken] == ["asserter-basis-pair", "source-missing"]
    kept, none = sound_agrees(sound)
    assert kept is sound and not none
