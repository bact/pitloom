# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the licence sweep harness counts from the records of its typed
trial (``scripts/licence_sweep/_sweep_typed_report.py``), the moves
between two trees, and the same moves in the harness's diff
(``_sweep_diff.py``).

See also: ``test_licence_sweep_typed.py`` (the records themselves).
"""

from types import ModuleType
from typing import Any

import pytest

pytestmark = pytest.mark.platform


def _element(name: str, kind: str = "dist", **conclusion: Any) -> dict[str, Any]:
    """A ``typed`` record that states MIT once; *conclusion* sets what
    is concluded (nothing, reason ``unknown``, without it)."""
    end: dict[str, Any] = {
        "expression": None,
        "rule": None,
        "reason": None if conclusion.get("expression") else "unknown",
        "blocked_by": None,
        "left_out": [],
    }
    return {
        "record": "typed",
        "id": f"typed:{kind}:{name}",
        "kind": kind,
        "name": name,
        "statements": [
            {
                "label": "License",
                "outcome": "id",
                "expression": "MIT",
                "candidates": [],
                "similarity": None,
            }
        ],
        "no_text": [],
        "conclusion": {**end, **conclusion},
    }


_MIT_ALONE = {"expression": "MIT", "rule": "sole-statement"}


def _base_and_head() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    notice = {
        "label": "COPYING",
        "outcome": "notice",
        "expression": None,
        "candidates": ["Apache-2.0", "MIT"],
        "similarity": 0.9,
    }
    blocked = {"reason": "statement-blocks", "blocked_by": "COPYING"}
    base = [
        _element("same 1.0", **_MIT_ALONE),
        _element("gains 1.0"),
        _element("loses 1.0", **_MIT_ALONE),
        _element("other 1.0", **_MIT_ALONE),
        _element("rule 1.0", **_MIT_ALONE),
        _element("reason 1.0"),
        _element("reads 1.0", **_MIT_ALONE),
        _element("leaves 1.0"),
        _element("root 1.0", "sdist"),
        {"record": "file", "id": "f", "kind": "dist"},
    ]
    head = [
        _element("same 1.0", **_MIT_ALONE),
        _element("gains 1.0", **_MIT_ALONE, left_out=["classifiers"]),
        _element("loses 1.0", reason="differs"),
        _element("other 1.0", expression="ISC", rule="sole-statement"),
        _element("rule 1.0", expression="MIT", rule="statements-agree"),
        {**_element("reason 1.0", **blocked), "no_text": ["GONE"]},
        {**_element("reads 1.0", **_MIT_ALONE), "statements": [notice]},
        _element("new 1.0", **_MIT_ALONE),
        _element("root 1.0", "sdist"),
    ]
    return base, head


def test_the_counts_and_the_moves_of_two_trees(sweep: dict[str, ModuleType]) -> None:
    report = sweep["_sweep_typed_report"]
    base, head = _base_and_head()
    assert report.typed_summary(base, "dist") == {
        "elements": 8,
        "concluded": 5,
        "rules": {"sole-statement": 5},
        "nothing": {"unknown": 3},
        "skipped": [],
        "left out": [],
        "statement-blocks": [],
        "variant": [],
    }
    after = report.typed_summary(head, "dist")
    assert (after["elements"], after["concluded"]) == (8, 6)
    assert after["rules"] == {"sole-statement": 5, "statements-agree": 1}
    assert after["nothing"] == {"differs": 1, "statement-blocks": 1}
    gains = "gains 1.0: License=id:MIT -> MIT (sole-statement) left_out=classifiers"
    assert after["left out"] == [gains]
    blocked = (
        "reason 1.0: License=id:MIT no_text=GONE -> - (statement-blocks) "
        "blocked_by=COPYING"
    )
    assert after["statement-blocks"] == [blocked]

    moves = report.typed_moves(base, head, "dist")
    assert {
        name: [m["id"].split(":")[2] for m in found] for name, found in moves.items()
    } == {
        "gained": ["gains 1.0"],
        "lost": ["loses 1.0"],
        "changed": ["other 1.0"],
        "rule": ["rule 1.0"],
        "reason": ["reason 1.0"],
        "statements": ["reads 1.0"],
        "elements": ["leaves 1.0", "new 1.0"],
    }
    assert moves["gained"][0]["before"] == "gains 1.0: License=id:MIT -> - (unknown)"
    assert moves["gained"][0]["after"] == gains
    assert moves["statements"][0]["after"] == (
        "reads 1.0: COPYING=notice:[Apache-2.0+MIT]@0.9 -> MIT (sole-statement)"
    )
    assert [m["after"] for m in moves["elements"]] == [
        None,
        moves["elements"][1]["after"],
    ]
    assert not any(report.typed_moves(base, base, "dist").values())
    assert not any(report.typed_moves(base, head, "sdist").values())

    whole = report.typed_report({"base": base, "head": head})
    assert whole["sdist"]["nothing"] == ["root 1.0: License=id:MIT -> - (unknown)"]
    assert whole["dist"]["nothing"] == [moves["lost"][0]["after"], blocked]
    assert "moves" not in report.typed_report({"base": base})["dist"]
    text = report.render_typed(whole, {"base": {"id": "tree"}, "head": {"id": "tree"}})
    assert "concluded                              5       6\n" in text
    assert "nothing: unknown                       3       0\n" in text
    assert "### Moved, gained (1)\n\n- typed:dist:gains 1.0\n" in text
    assert text.endswith("### Variant near miss (0)\n\n")

    trial = report.typed_trials(head)[
        "the typed modules over the installed distributions"
    ]
    assert {name: len(lines) for name, lines in trial.items()} == {
        "concluded by sole-statement": 5,
        "concluded by statements-agree": 1,
        "nothing: differs": 1,
        "nothing: statement-blocks": 1,
        "a value left out": 1,
        "a statement blocks": 1,
        "a variant of the licence concluded": 0,
        "not read": 0,
    }


def test_the_diff_lists_a_typed_element_that_moved(
    sweep: dict[str, ModuleType],
) -> None:
    diff = sweep["_sweep_diff"]
    base, head = _base_and_head()
    typed = [r for r in base if r["record"] == "typed"]
    assert diff.diff_records(typed, typed) == {}
    moves = diff.diff_records(typed, head)
    assert set(moves) == {
        "record gained",
        "record lost",
        "typed conclusion changed",
        "typed statement changed",
    }
    assert {"typed conclusion changed", "typed statement changed"} <= set(diff.KINDS)
    concluded = moves["typed conclusion changed"]
    assert [m["id"].split(":")[2] for m in concluded] == [
        "gains 1.0",
        "loses 1.0",
        "other 1.0",
        "reason 1.0",
        "rule 1.0",
    ]
    assert concluded[0]["after"]["left_out"] == ["classifiers"]
    # A statement read otherwise, and a file that lost its text.
    assert [m["id"].split(":")[2] for m in moves["typed statement changed"]] == [
        "reads 1.0",
        "reason 1.0",
    ]


def _near_miss(concluded: str, *candidates: str, expression: str | None = None) -> Any:
    record = _element("v 1.0", expression=concluded, rule="sole-statement")
    record["statements"].append(
        {
            "label": "COPYING",
            "outcome": "notice",
            "expression": expression,
            "candidates": list(candidates),
            "similarity": 0.9,
        }
    )
    return record


@pytest.mark.parametrize(
    ("concluded", "candidates", "expression", "variant"),
    [
        ("GPL-2.0-only", ("GPL-2.0-or-later",), None, True),
        ("GPL-2.0-or-later", ("GPL-2.0-only",), None, True),
        ("GPL-2.0+", ("GPL-2.0-only",), None, True),
        ("GPL-2.0-only", ("GPL-2.0-only",), None, False),
        ("GPL-2.0-only", ("GPL-3.0-or-later",), None, False),
        ("GPL-2.0-only", ("GPL-2.0-or-later",), "GPL-2.0-or-later", False),
        ("MIT", ("MIT-0", "X11"), None, False),
        ("GPL-2.0-only", (), None, False),
        ("MIT OR GPL-2.0-only", ("GPL-2.0-or-later",), None, True),
        ("GPL-2.0-only OR MIT", ("GPL-2.0-or-later OR MIT",), None, True),
        ("(MIT AND GPL-2.0-only)", ("GPL-2.0+",), None, True),
        ("MIT OR GPL-3.0-only", ("GPL-2.0-or-later",), None, False),
        ("MIT OR ISC", ("MIT OR ISC",), None, False),
        ("GPL-2.0-only WITH X", ("GPL-2.0-or-later",), None, True),
    ],
    ids=[
        "only",
        "later",
        "plus",
        "same",
        "other",
        "declared",
        "prefix",
        "none",
        "or",
        "both-compound",
        "paren",
        "compound-other",
        "compound-same",
        "with",
    ],
)
def test_a_variant_near_miss_is_counted(
    sweep: dict[str, ModuleType],
    concluded: str,
    candidates: tuple[str, ...],
    expression: str | None,
    variant: bool,
) -> None:
    report = sweep["_sweep_typed_report"]
    record = _near_miss(concluded, *candidates, expression=expression)
    assert report.is_variant_near_miss(record) is variant
    assert len(report.typed_summary([record], "dist")["variant"]) == int(variant)
    nothing = _element("n 1.0")
    nothing["statements"] = record["statements"]
    assert not report.is_variant_near_miss(nothing)


def test_an_element_not_read_is_listed_not_dropped(
    sweep: dict[str, ModuleType],
) -> None:
    report = sweep["_sweep_typed_report"]
    skipped = {
        "record": "typed-skipped",
        "id": "typed:sdist:a/x.tar.gz",
        "kind": "sdist",
        "reason": "PKG-INFO is a link",
    }
    records = [skipped, _element("r 1.0", "sdist")]
    assert report.typed_summary(records, "sdist")["skipped"] == [
        "typed:sdist:a/x.tar.gz: PKG-INFO is a link"
    ]
    assert report.typed_summary(records, "dist")["skipped"] == []
    whole = report.typed_report({"base": records})
    text = report.render_typed(whole, {"base": {"id": "tree"}})
    assert report.unread_warnings(whole) == [
        "WARNING: not read, typed:sdist:a/x.tar.gz: PKG-INFO is a link"
    ]
    assert "### Not read (1)\n\n- typed:sdist:a/x.tar.gz: PKG-INFO is a link\n" in text
