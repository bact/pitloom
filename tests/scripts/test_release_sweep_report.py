# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The release sweep (``scripts/release_sweep``): the rules and the report.

See also: ``test_release_sweep.py`` (what it reads, the kinds of difference),
``test_release_sweep_run.py`` (the runs, the bisection, the tool).
"""

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest


def test_a_comment_entry_follows_the_rule_of_its_statement(rs: SimpleNamespace) -> None:
    def rule_of(kind: str) -> Any:
        return rs.rules.rule_of(kind, "r-pypi-x/full")

    entry = rule_of("provenance Package wheel_tags gone")
    assert entry is not None
    assert rule_of("comment-line Package wheel_tags gone") is entry
    # Gone from the comment alone is another change than gone.
    alone = rule_of("comment-line Package author gone")
    assert alone is not rule_of("provenance Package author gone")
    assert rule_of("property Package software_nothing added") is None


def test_a_rule_names_a_kind_only_in_the_runs_it_was_read_in(
    rs: SimpleNamespace, table: Any
) -> None:
    table({"what": "first", "runs": ("a/*", "b/*")}, {"what": "rest", "runs": ("c/*",)})
    said = {run: rs.rules.rule_of("x", f"{run}/full") for run in "abcd"}
    assert {k: v and v.what for k, v in said.items()} == {
        "a": "first",
        "b": "first",
        "c": "rest",
        "d": None,
    }
    table({"what": "one value", "was": ("unknown", "a*")})
    values = ("unknown", "abc", "1.0", "")
    said = {was: rs.rules.rule_of("x", "a/full", was) for was in values}
    assert [was for was, rule in said.items() if rule] == ["unknown", "abc"]
    table({"what": "first", "runs": ("a/*", "b/*")}, {"what": "rest", "runs": ("c/*",)})
    sweep = _swept(rs, ("x", False))
    sweep.kinds["x"] = [sweep.kinds["x"][0], rs.diff.Difference("x", "c/f", *"s12")]
    left = rs.report.unruled(sweep.kinds)
    assert [one.run for one in left["x"]] == ["a|b/full"]


_CHANGELOG = """# Changelog

## [Unreleased]

### Added

- The first
  thing is told ([#1], [#2])
- A second line of some words, `with code that is long enough to be cut at the
  hundredth character of the line` ([#3])
- A third line ([#3], [#12])

## [0.1] - 2026-01-01

- An old thing ([#4])

[#1]: https://example.org/1
"""


def _swept(rs: SimpleNamespace, *kinds: tuple[str, bool]) -> Any:
    held = {
        kind: [rs.diff.Difference(kind, "a|b/full", "s", "1", "2", lost)]
        for kind, lost in kinds
    }
    ends = (("v0", "0" * 40), ("HEAD", "1" * 40))
    return rs.report.Sweep(*ends, ["a/full", "a/minimal"], held, {})


@pytest.fixture(name="table")
def table_fixture(rs: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Puts rules in place of the table."""
    make = rs.rules.Rule

    def put(*rules: dict[str, Any]) -> None:
        held = {"area": "Area", "what": "w", "pulls": (1,), "told": ""}
        made = tuple(make(**{**held, "patterns": ("x*",), **one}) for one in rules)
        monkeypatch.setattr(rs.rules, "RULES", made)
        monkeypatch.setattr(rs.report, "RULES", made)

    return put


def test_a_value_no_rule_was_read_for_is_of_no_rule(
    rs: SimpleNamespace, table: Any
) -> None:
    table({"what": "one", "was": ("1",)})
    sweep = _swept(rs, ("x", False))
    sweep.kinds["x"].append(rs.diff.Difference("x", "c/full", "s", "9", "2"))
    assert [one.run for one in rs.report.unruled(sweep.kinds)["x"]] == ["c/full"]
    assert "- one (#1; 1 runs)." in rs.report.report(sweep, "")


@pytest.mark.parametrize(
    ("again", "told"),
    [
        ({}, None),
        ({"head": "3"}, "1 in 1 runs, now 1 in 1"),
        ({"base": "3"}, "1 in 1 runs, now 1 in 1"),
        ({"subject": "t"}, "1 in 1 runs, now 1 in 1"),
        ({"run": "b/full"}, "1 in 1 runs, now 1 in 1"),
        ({"kind": "y"}, "0 in 0 runs, now 1 in 1"),
        (None, "1 in 1 runs, now 0 in 0"),
    ],
    ids=lambda value: "",
)
def test_a_difference_that_was_not_read_is_told(
    rs: SimpleNamespace, tmp_path: Path, again: Any, told: str | None
) -> None:
    held = {"kind": "x", "run": "a/full", "subject": "s", "base": "1", "head": "2"}
    path = tmp_path / "seen.jsonl"
    # The environment of the sweep is another on each machine.
    here = rs.diff.Difference(**{**held, "run": "p-env/full", "head": "8"})
    rs.seen.write_seen(path, {"x": [rs.diff.Difference(**held), here]})
    new: dict[str, list[Any]] = {}
    if again is not None:
        one = rs.diff.Difference(**{**held, **again})
        new = {one.kind: [one]}
    said = rs.seen.changed(path, new)
    assert (told is None) == (not said)
    assert told is None or any(line.endswith(told) for line in said)


def test_the_order_of_the_differences_read_is_free(
    rs: SimpleNamespace, tmp_path: Path
) -> None:
    ones = [rs.diff.Difference("x", run, "s", "1", "2") for run in ("a/f", "b/f")]
    path = tmp_path / "seen.jsonl"
    assert rs.seen.changed(path, {"x": ones})  # nothing read yet
    rs.seen.write_seen(path, {"x": ones})
    assert not rs.seen.changed(path, {"x": ones[::-1]})


def test_the_report_lists_the_untold_and_the_lost(
    rs: SimpleNamespace, table: Any
) -> None:
    table(
        {
            "what": "told|one",
            "told": "first thing is told",
            "patterns": ("property a*",),
        },
        {
            "what": "untold",
            "lost": "a fact",
            "lost_in": ("* gone",),
            "patterns": ("property b*",),
            "instead": "the rest is elsewhere",
        },
        {"what": "moved", "instead": "elsewhere", "patterns": ("property c*",)},
    )
    kinds = [(f"property {name} gone", True) for name in "abc"]
    kinds += [("property b changed", True), ("property b2 gone", False)]
    sweep = _swept(rs, *kinds, ("exit 0 -> 9", False))
    # Of a kind that loses nothing, or not what the rule says: not counted.
    for at, kind in enumerate(("property b changed", "property b2 gone")):
        said = (kind, f"other{at}/full", "s", "1", "2", at == 0)
        sweep.kinds[kind] = [rs.diff.Difference(*said)]
    text = rs.report.report(sweep, _CHANGELOG)
    parts = dict(part.split("\n", 1) for part in text.split("\n## ")[1:])
    untold = parts["Changes no change log line tells"]
    assert "- untold (#1; 3 runs)." in untold
    assert "- Not read yet: `exit 0 -> 9` (1 runs)." in untold
    assert "told|one" not in untold
    lost, kept = parts["Facts lost"].split("Gone, and not a loss:")
    assert lost.strip() == "- a fact (#1; **not told**; 1 runs)."
    assert kept.strip().splitlines() == [
        "- untold (#1): the rest is elsewhere.",
        "- moved (#1): elsewhere.",
    ]
    assert (
        '| told\\|one | #1 | 1 | 1 | "first thing is told" |'
        in parts["Every change, by area"]
    )
    left = parts["Change log lines the sweep does not show"]
    assert "2 of 3: " in left
    assert left.strip().splitlines()[-1] == "#3 (2), #12."
    second, third = rs.report.unshown(sweep, _CHANGELOG)
    assert second.endswith("character of the line` ([#3])")
    assert third == "A third line ([#3], [#12])"
    assert "Inputs: 1, runs: 2 on each side, kinds of difference: 6 in 3" in text


def test_a_report_of_nothing_says_none(rs: SimpleNamespace, table: Any) -> None:
    table()
    text = rs.report.report(_swept(rs), "")
    assert text.count("\nNone.\n") == 4
    assert "0 of 0: " in text


@pytest.mark.parametrize(
    ("rule", "kind", "wrong"),
    [
        ({"told": "first thing is told"}, ("x", False), None),
        ({"told": "never said"}, ("x", False), "no change log line says"),
        (
            {"told": "first thing is told", "pulls": (9,)},
            ("x", False),
            "none of the PRs",
        ),
        ({"told": "An old thing", "pulls": (4,)}, ("x", False), "no change log line"),
        ({"patterns": ("y",)}, None, "no difference reaches"),
        ({"patterns": ("property*",)}, ("property a gone", True), "not said where"),
        ({"patterns": ("prov*",)}, ("provenance a gone", True), "not said where"),
        ({"patterns": ("prov*",)}, ("comment-line a gone", True), "not said where"),
        ({"patterns": ("c*", "e*")}, ("entry a gone", True), "match no difference: c*"),
        ({"patterns": ("prov* added",)}, ("comment-line a added", False), None),
        ({"patterns": ("e*",)}, ("entry a gone", True), "not said where"),
        ({"patterns": ("c*",)}, ("claim a gone", True), "not said where"),
        *(
            ({"patterns": ("*",)}, (f"{part} a changed", True), "not said where")
            for part in ("conflict", "element", "enrichment", "metadata", "outcome")
        ),
        *(
            ({"patterns": ("*",)}, (f"{part} a changed", True), "not said where")
            for part in ("relationship", "sbom", "stand-in")
        ),
        ({"patterns": ("*",)}, ("unlisted a changed", True), None),
        (
            {"patterns": ("p*",), "lost": "a", "lost_in": ("*b gone",)},
            ("property a gone", True),
            "not said where",
        ),
        ({"patterns": ("prov*",)}, ("provenance a changed", True), None),
        ({"patterns": ("p*",), "lost": "a"}, ("property a gone", True), None),
        ({"patterns": ("p*",), "instead": "a"}, ("property a gone", True), None),
        ({"patterns": ("p*",)}, ("property a gone", False), None),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_a_stale_rule_is_told(
    rs: SimpleNamespace, table: Any, rule: Any, kind: Any, wrong: str | None
) -> None:
    table(rule)
    said = rs.report.stale_rules(_swept(rs, *([kind] if kind else [])), _CHANGELOG)
    assert bool(said) == (wrong is not None)
    assert wrong is None or any(wrong in one for one in said)


def test_the_report_is_put_between_the_marks(
    rs: SimpleNamespace, tmp_path: Path
) -> None:
    path = tmp_path / "page.md"
    begin = "<!-- release-sweep: begin (written by scripts/release_sweep) -->"
    path.write_bytes(
        f"before\n{begin}\nold\n<!-- release-sweep: end -->\nafter\n".encode()
    )
    rs.report.write_report(path, "new\n")
    once = path.read_bytes()
    rs.report.write_report(path, "new\n")
    assert path.read_bytes() == once
    assert once.startswith(b"before\n") and once.endswith(b"-->\nafter\n")
    assert b"\nnew\n" in once and b"old" not in once
    path.write_bytes(b"no marks\n")
    with pytest.raises(ValueError, match="has no line"):
        rs.report.check_page(path)


def test_an_area_has_one_heading(rs: SimpleNamespace, table: Any) -> None:
    """A rule that must be asked first may stand apart from those of its area."""
    areas = ("A", "B", "A")
    table(
        *(
            {"area": a, "what": f"w{i}", "patterns": (f"k{i}",)}
            for i, a in enumerate(areas)
        )
    )
    text = rs.report.report(_swept(rs, *((f"k{i}", False) for i in range(3))), "")
    marks = [ln[:6] for ln in text.splitlines() if ln.startswith(("### ", "| w"))]
    assert marks == ["### A", "| w0 |", "| w2 |", "### B", "| w1 |"]
