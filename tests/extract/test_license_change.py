# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.extract._license_change: the change facets of a
licence value LicenseID rewrote, and today's keys printed from them.

See also: ``test_license_resolve.py`` (the reading the facets come from,
and the keys on real values) and
``tests/core/test_legacy_licence_entry.py`` (the printer).
"""

from __future__ import annotations

from dataclasses import replace
from importlib.metadata import version

import pytest

from pitloom.core import claim as cm
from pitloom.extract._license import tag_deprecated_license_ids
from pitloom.extract._license_change import (
    NO_CHANGE,
    ValueChange,
    deprecated_notes,
    normalization_notes,
    value_change,
)
from pitloom.extract._license_resolve import DeclaredResolution, resolve_value
from pitloom.extract._licenseid_tool import licenseid_tool

#: The claim's ``Tool`` (space form) and the one today's entry prints.
_TOOL = f"licenseid {version('licenseid')}"
_PRINTED_TOOL = f"licenseid=={version('licenseid')}"
_APACHE = "Apache2 -> Apache-2.0 (separator, version_spelling)"
_SMLNJ = "StandardML-NJ -> SMLNJ (deprecated_equal_successor)"
_LATER = "-> GPL-2.0-or-later (plus_to_or_later)"


def _read(value: str) -> DeclaredResolution:
    found = resolve_value(value)
    assert found is not None
    return found


@pytest.mark.parametrize(
    ("written", "kinds", "resolutions", "expansions", "superseded"),
    [
        ("MIT", None, (), (), None),
        # Form alone: no written value, no tool, no step.
        ("mit", (cm.CHANGE_FORM,), (), (), None),
        ("Apache2", (cm.CHANGE_RESPELLED,), ((1, _APACHE),), (), None),
        # An invisible character is no matter of form; blank space is.
        ("MIT\u200b", (cm.CHANGE_RESPELLED,), (), (), None),
        ("MIT\u00a0", (cm.CHANGE_FORM,), (), (), None),
        (
            "GPL-2.0+",
            (cm.CHANGE_EXPANDED,),
            (),
            ((1, "GPL-2.0+ -> GPL-2.0-or-later (plus_to_or_later)"),),
            None,
        ),
        (
            "Apache2 OR GPL-3.0+",
            (cm.CHANGE_RESPELLED, cm.CHANGE_EXPANDED),
            ((1, _APACHE),),
            ((2, "GPL-3.0+ -> GPL-3.0-or-later (plus_to_or_later)"),),
            None,
        ),
        # LicenseID's category of the whole is the qualifier's alone.
        (
            "GPL-2.0+ OR StandardML-NJ",
            (cm.CHANGE_RESPELLED, cm.CHANGE_EXPANDED),
            ((2, _SMLNJ),),
            ((1, f"GPL-2.0+ {_LATER}"),),
            None,
        ),
        (
            "StandardML-NJ OR GPL-2.0+",
            (cm.CHANGE_RESPELLED, cm.CHANGE_EXPANDED),
            ((1, _SMLNJ),),
            ((2, f"GPL-2.0+ {_LATER}"),),
            None,
        ),
        # A deprecated id is recorded as written: superseded, no change.
        ("GPL-2.0", None, (), (), "GPL-2.0 (GPL-2.0-only or GPL-2.0-or-later)"),
        (
            "gpl-2.0 OR LGPL-2.1",
            (cm.CHANGE_FORM,),
            (),
            (),
            "GPL-2.0 (GPL-2.0-only or GPL-2.0-or-later);"
            " LGPL-2.1 (LGPL-2.1-only or LGPL-2.1-or-later)",
        ),
    ],
    ids=[
        "as-written",
        "form",
        "respelled",
        "invisible",
        "blank",
        "expanded",
        "both",
        "renamed-after",
        "renamed-before",
        "deprecated",
        "two",
    ],
)
def test_value_change(
    written: str,
    kinds: tuple[str, ...] | None,
    resolutions: tuple[tuple[int, str], ...],
    expansions: tuple[tuple[int, str], ...],
    superseded: str | None,
) -> None:
    resolved = _read(written)
    found = value_change(written, resolved.expression, resolved)
    assert found.superseded == superseded
    assert (found.resolutions, found.expansions) == (resolutions, expansions)
    if kinds is None:
        assert found.change is None
    else:
        assert found.change is not None
        assert found.change.kinds == kinds
        decided = kinds != (cm.CHANGE_FORM,)
        assert found.change.written == (written if decided else None)
        assert found.change.tool == (_TOOL if decided else None)


def test_the_tool_of_a_change_is_the_callers_when_given() -> None:
    resolved = _read("Apache2")
    change = value_change("Apache2", "Apache-2.0", resolved, tool="other 1").change
    assert change is not None
    assert change.tool == "other 1"
    assert licenseid_tool() == _TOOL == resolved.tool


def test_a_resolution_with_no_step_names_its_category() -> None:
    """LicenseID may decide with no step it names, or one of form alone: the
    category stands in, in the claim and in today's entry."""
    resolved = _read("Apache2")
    entry = f"Apache2 -> Apache-2.0 ({resolved.category})"
    for steps in ((), ("id_case",)):
        operand = replace(resolved.operands[0], steps=steps)
        given = replace(resolved, steps=(), operands=(operand,))
        change = value_change("Apache2", "Apache-2.0", given)
        assert change.resolutions == ((1, entry),)
        notes = normalization_notes("Apache2", "Apache-2.0", given)
        assert f" | Resolution-1: {entry} | " in notes


@pytest.mark.parametrize(
    ("raw", "value", "read", "expected"),
    [
        (" MIT ", "MIT", True, ""),
        ("UNKNOWN", "NOASSERTION", False, " | Normalized-From: UNKNOWN"),
        (" mit", "MIT", True, f" | Normalized-From: mit | Tool: {_PRINTED_TOOL}"),
        (
            "GPL-2.0+",
            "GPL-2.0-or-later",
            True,
            " | Normalized-From: GPL-2.0+ | Expansion-1: plus_to_or_later"
            f" | Tool: {_PRINTED_TOOL}",
        ),
        # The deprecated ids are the other printer's: never written here.
        (
            "gpl-2.0",
            "GPL-2.0",
            True,
            f" | Normalized-From: gpl-2.0 | Tool: {_PRINTED_TOOL}",
        ),
    ],
    ids=["as-written", "no-reading", "form", "expanded", "deprecated"],
)
def test_normalization_notes(raw: str, value: str, read: bool, expected: str) -> None:
    resolved = _read(raw.strip()) if read else None
    assert normalization_notes(raw, value, resolved) == expected


def test_normalization_notes_of_a_respelled_value() -> None:
    resolved = _read("Apache2")
    steps = ", ".join(resolved.steps)
    assert steps
    assert normalization_notes("Apache2", "Apache-2.0", resolved) == (
        " | Normalized-From: Apache2 | Method: licenseid_resolution"
        f" | Resolution-1: Apache2 -> Apache-2.0 ({steps}) | Tool: {_PRINTED_TOOL}"
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, ""),
        ("MIT", ""),
        (
            "GPL-2.0",
            " | Deprecated-License-Id: GPL-2.0 (GPL-2.0-only or GPL-2.0-or-later)",
        ),
    ],
    ids=["no-reading", "current", "deprecated"],
)
def test_deprecated_notes(value: str | None, expected: str) -> None:
    resolved = None if value is None else _read(value)
    assert deprecated_notes(resolved) == expected
    assert NO_CHANGE == ValueChange()


def test_no_notes_when_the_resolver_has_no_reading_now() -> None:
    """The resolver names no licence (``Acme2``, even with the database):
    no key of its own is written, only the value as written."""
    assert resolve_value("Acme2") is None
    assert tag_deprecated_license_ids("P", "Acme2") == "P"
    assert normalization_notes("Acme2", "MIT", None) == " | Normalized-From: Acme2"
