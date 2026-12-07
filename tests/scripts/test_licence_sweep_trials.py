# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The trials and file counters of the licence sweep harness
(``scripts/licence_sweep``): rule X of D8a with its tie rules, the route
of a file that matches nothing and its second conditions, the built
texts, and the counters read off file records.

See also: ``test_licence_sweep_records.py`` (the element records and the
diff), ``test_licence_sweep.py`` (the corpus and a real run).
"""

from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.licence_sweep_shared import file_record as _file
from tests.licence_sweep_shared import read as _read
from tests.licence_sweep_shared import row as _row

pytestmark = pytest.mark.platform


def test_file_counters(sweep: dict[str, ModuleType]) -> None:
    counters = sweep["_sweep_counters"]
    notice = _row("Apache-2.0", 1.0, 0.92, coverage=0.06)
    files = [
        _read("a", [notice, _row("FSL-1.1-ALv2", 0.9, 0.96)], notice="Apache-2.0"),
        # Under 0.8 coverage, but LicenseID holds the text whole: no fragment.
        _read(
            "b", [_row("MIT", 1.0, 0.5, coverage=0.5, texts=["MIT"])], expression="MIT"
        ),
        _read("c", [_row("MIT", 1.0, 1.0), _row("ISC", 1.0, 0.9)]),
        # Twins at the top are one text, no tie.
        _read(
            "d",
            [
                _row("GPL-2.0-only", 1.0, 1.0, same_text=["GPL-2.0-or-later"]),
                _row("GPL-2.0-or-later", 1.0, 1.0),
            ],
            expression="GPL-2.0-only",
        ),
        _read("e", [_row("RPL-1.1", 0.74, 0.74, coverage=0.9)]),
        _read("f", []),
        _file(
            id="g",
            tag={"ids": ["MIT"], "beside_chars": 0, "beside_first": None},
            readings={"": {}},
        ),
    ]
    found = counters.counters(files)
    ids = {name: [row["id"] for row in rows] for name, rows in found["lists"].items()}
    assert ids["fragment ranks first"] == ["a"]
    assert found["lists"]["fragment ranks first"][0]["second"] == "FSL-1.1-ALv2"
    assert ids["tie at the top"] == ["c"]
    assert ids["first row under the gate"] == ["e"]
    assert ids["no row from LicenseID"] == ["f"]
    assert ids["holds an SPDX-License-Identifier tag"] == ["g"]
    assert ids["under 100 characters"] == ["g"]
    assert ids["an id although similarity is under the gate"] == ["b"]
    trial = found["trials"][
        "a whole-file notice, by similarity (D8a as first proposed)"
    ]
    assert trial["0.92"] == ["Apache-2.0 0.92 a"] and trial["0.94"] == []
    near = found["trials"]["a near miss under the gate, by similarity (D8b)"]
    assert near["0.7"] == ["RPL-1.1 0.74 e"] and near["0.75"] == []
    assert found["readings"][""] == {"answer": 2, "none": 4, "notice": 1}


def test_rule_x_and_its_tie_rules(
    sweep: dict[str, ModuleType],
) -> None:
    trials = sweep["_sweep_trials"]

    def stripped(name: str, *rows: dict[str, Any], **more: Any) -> dict[str, Any]:
        strip = {"removed": 1, "chars": 400, "row_count": len(rows), "rows": list(rows)}
        before = _row("Apache-2.0", 1.0, 0.92, coverage=0.06)
        return {**_read(name, [before], notice="Apache-2.0"), "strip": strip, **more}

    exact = _row("Apache-2.0", 1.0, 1.0, coverage=0.05)
    files = [
        stripped("a", exact, _row("FSL-1.1-ALv2", 1.0, 1.0, coverage=0.15)),
        stripped("b", _row("Apache-2.0", 1.0, 0.93, coverage=0.05)),
        # Each fails one test only: too much of the text, a whole text,
        # under the gate, several texts, no fragment first before the strip.
        stripped("c", _row("MIT", 1.0, 1.0, coverage=0.2)),
        stripped("d", _row("MIT", 1.0, 1.0, coverage=0.05, texts=["MIT"])),
        stripped("e", _row("MIT", 0.84, 1.0, coverage=0.05)),
        stripped("f", exact, readings={"": {"several": ["MIT", "ISC"]}}),
        {**_read("g", [exact]), "strip": None},
    ]
    alone = trials.strip_trial(files, "alone")
    assert alone["0.93"] == [
        "Apache-2.0 0.93 before=0.92 coverage=0.05 removed=1 tied=- b"
    ]
    assert alone["0.95"] == alone["1.0"] == []
    # A tie is broken by a rule, never by the order of the rows.
    fsl = _row("FSL-1.1-ALv2", 1.0, 1.0, coverage=0.15)
    gpl = _row("GPL-3.0-or-later", 1.0, 1.0, coverage=0.018, named=True)
    gpl["same_text"] = ["GPL-3.0-only"]
    twin = _row("GPL-3.0-only", 1.0, 1.0, coverage=0.018, named=True)
    lgpl = _row("LGPL-3.0-or-later", 1.0, 1.0, coverage=0.015)
    for rows, by_coverage, by_name in (
        ([{**exact, "named": True}, fsl], "Apache-2.0", "Apache-2.0"),
        ([fsl, {**exact, "named": True}], "Apache-2.0", "Apache-2.0"),
        ([gpl, lgpl, twin], "LGPL-3.0-or-later", "GPL-3.0-or-later"),
        # Nothing tells these apart: no id.
        ([exact, {**fsl, "coverage": 0.05}], None, None),
        ([{**exact, "named": True}, {**fsl, "named": True}], "Apache-2.0", None),
    ):
        picked = [
            (trials.pick_at_top(rows, tie) or {}).get("expression")
            for tie in trials.TIE_RULES
        ]
        assert picked == [None, by_coverage, by_name]
    assert trials.pick_at_top([gpl, twin], "alone") == gpl
    named_tie = trials.strip_trial(files, "named in the text")
    assert named_tie["1.0"] == []
    files[0] = stripped("a", {**exact, "named": True}, fsl)
    assert trials.strip_trial(files, "named in the text")["1.0"] == [
        "Apache-2.0 1.0 before=0.92 coverage=0.05 removed=1 tied=FSL-1.1-ALv2 a"
    ]
    assert len(trials.strip_trial(files, "lowest coverage")["0.9"]) == 2


def test_the_route_of_a_file_that_matches_nothing(
    sweep: dict[str, ModuleType],
) -> None:
    trials = sweep["_sweep_trials"]

    def named(name: str, rows: list[dict[str, Any]], **more: Any) -> dict[str, Any]:
        return {**_read(name, rows), "id": name, **more}

    far, near = _row("RPL-1.1", 0.74, 0.74), _row("MIT", 0.84, 0.8)
    routes = trials.nothing_by_route(
        [
            named("x/LICENSE.md", []),
            named("x/licenses/AUTHORS", []),
            named("x/NOTICE", [far]),
            named("s.tar.gz!s-1/COPYING", [far], kind="sdist"),
            named("s.tar.gz!s-1/vendor/COPYING", [far], kind="sdist"),
            # Not "nothing": a near miss, an answer, several texts, too
            # short, a probe.
            named("n/LICENSE", [near]),
            named("o/LICENSE", [_row("MIT", 1.0, 0.5)]),
            named("p/LICENSE", [], readings={"": {"several": ["MIT", "ISC"]}}),
            named("q/LICENSE", [], chars=99),
            named("probe/LICENSE", [], kind="probe"),
        ]
    )
    project, dependency = (
        [line.split(" ", 3)[3] for line in lines] for lines in routes.values()
    )
    assert project == ["x/LICENSE.md", "s.tar.gz!s-1/COPYING"]
    assert dependency == [
        "x/licenses/AUTHORS",
        "s.tar.gz!s-1/vendor/COPYING",
        "x/NOTICE",
    ]
    assert routes[next(iter(routes))][0].startswith("- - ")


def test_the_second_conditions_of_a_file_that_matches_nothing(
    sweep: dict[str, ModuleType],
) -> None:
    trials = sweep["_sweep_trials"]
    far = _row("RPL-1.1", 0.74, 0.74)
    at_gate = _row("MIT", trials.GATE, 1.0)

    def named(name: str, rows: list[dict[str, Any]], *words: str) -> dict[str, Any]:
        return {**_read(name, rows), "id": name, "words": list(words)}

    def dist(path: str, rows: list[dict[str, Any]], *words: str) -> dict[str, Any]:
        shown = f"site-packages/d-1.dist-info/licenses/{path}"
        return {**named(shown, rows, *words), "kind": "dist", "sha256": "d" * 64}

    found = trials.second_condition(
        [
            named("x/LICENSE", [far] * 12, "licence", "rights"),
            named("x/AUTHORS", []),
            named("x/NOTICE", [far, far], "copyright"),
            # The same bytes at a second path: said once by content,
            # once a path by name.
            {**named("y/NOTICE", [far, far], "copyright"), "sha256": "x/NOTICE" * 64},
            # At the top of an installed distribution and deep in it:
            # the same bytes, on the project route only at the top.
            dist("LICENSE", [far]),
            dist("src/vendor/LICENSE", [far]),
            # A probe counts by its text, and has no name.
            {**named("probe/custom", [far]), "kind": "probe"},
            # An answer at the gate does not match nothing.
            named("o/LICENSE", [at_gate]),
            named("w/LICENSE", [at_gate], "licence"),
            {**named("s/LICENSE", [at_gate]), "chars": 99},
        ]
    )
    paths = {
        key: [line.split(" ")[-1].rpartition("licenses/")[2] for line in lines]
        for key, lines in found.items()
    }
    assert paths == {
        "LicenseID gives a row": ["probe/custom", "LICENSE", "x/LICENSE", "x/NOTICE"],
        "not: LicenseID gives a row": ["x/AUTHORS"],
        "holds a licence word": ["x/LICENSE", "x/NOTICE"],
        "not: holds a licence word": ["probe/custom", "LICENSE", "x/AUTHORS"],
        "holds two licence words": ["x/LICENSE"],
        "not: holds two licence words": [
            "probe/custom",
            "LICENSE",
            "x/AUTHORS",
            "x/NOTICE",
        ],
        "named as a licence file, at any depth": [
            "LICENSE",
            "src/vendor/LICENSE",
            "x/LICENSE",
            "x/NOTICE",
            "y/NOTICE",
        ],
        "not: named as a licence file, at any depth": ["x/AUTHORS"],
        "read on the project route (by its name)": ["LICENSE", "x/LICENSE"],
        "not: read on the project route (by its name)": [
            "src/vendor/LICENSE",
            "x/AUTHORS",
            "x/NOTICE",
            "y/NOTICE",
        ],
        "at the gate, with no licence word": ["o/LICENSE"],
    }
    # In the order of the paths, not of the digits of ``rows=``.
    assert found["holds a licence word"] == [
        "rows=12 words=licence+rights x/LICENSE",
        "rows=2 words=copyright x/NOTICE",
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Copyright 2024. All Rights Reserved.", ["copyright", "rights"]),
        ("The LICENCE permits it; no warranties, no liability.", None),
        ("Not liable for anything.", ["liable"]),
        ("You have the right to copy. Licensed.", ["licence", "rights"]),
        # A word inside another is not the word.
        ("Brightly lit; copyleft; a permanent wave.", []),
        ("", []),
    ],
)
def test_the_licence_words_of_a_text(
    sweep: dict[str, ModuleType], text: str, expected: "list[str] | None"
) -> None:
    files = sweep["_sweep_files"]
    every = ["liable", "licence", "permission", "warranty"]
    assert files.licence_words(text) == (every if expected is None else expected)


def test_every_probe_has_its_own_name_and_builds(
    sweep: dict[str, ModuleType], scripts_dir: Path
) -> None:
    probes = sweep["_sweep_probes"].PROBES
    groups = (
        sweep["_sweep_probe_headers"].HEADER_PROBES,
        sweep["_sweep_probe_headers"].TIE_PROBES,
        sweep["_sweep_probe_texts"].TEXT_PROBES,
    )
    # A name used twice would drop a probe without a word.
    assert sum(map(len, groups)) + 18 == len(probes)
    built = {
        name: sweep["_sweep_corpus"].build_text(scripts_dir.parent, parts)
        for name, parts in probes.items()
    }
    assert all(built.values())
    assert len(set(built.values())) == len(built)
    # Source stays ASCII; a CRLF probe keeps its line ends.
    assert all(text.isascii() for text in built.values())
    assert b"\r\n" in built["header+copyright-crlf"]


# pylint: disable-next=too-few-public-methods
class _Names:
    """Stands for ``LicenseDetector().db``: the normalised names."""

    names = {
        "Apache-2.0": "apache license 2 0",
        "LGPL-3.0-or-later": "gnu lesser general public license v3 0 or later",
        "GPL-3.0-or-later": "gnu general public license v3 0 or later",
        "MIT": "mit license",
        "Unlicense": "the unlicense",
        "0BSD": "bsd zero clause license",
    }

    def __init__(self) -> None:
        self.db = self

    def get_license_details(self, license_id: str) -> dict[str, str] | None:
        name = self.names.get(license_id)
        return None if name is None else {"norm_name": name}


@pytest.mark.parametrize(
    ("expression", "text", "expected"),
    [
        ("Apache-2.0", "Licensed under the Apache License, Version 2.0", True),
        ("Apache-2.0", "under the Apache\n  LICENSE", True),
        ("GPL-3.0-or-later", "the GNU General Public License as published", True),
        # The words in order and whole: the Lesser GPL is not the GPL.
        ("GPL-3.0-or-later", "the GNU Lesser General Public License", False),
        ("LGPL-3.0-or-later", "the GNU General Public License", False),
        ("MIT", "the Smit License", False),
        ("MIT", "under the MIT license.", True),
        ("0BSD", "BSD Zero Clause License", True),
        ("Unlicense", "this is the Unlicense", True),
        # An id the list does not know names nothing.
        ("Unknown-1.0", "the Unknown license", False),
    ],
)
def test_a_text_names_a_licence_by_the_words_of_its_name(
    sweep: dict[str, ModuleType], expression: str, text: str, expected: bool
) -> None:
    names = sweep["_sweep_files"].names_licence
    assert names(_Names(), expression, text) is expected
