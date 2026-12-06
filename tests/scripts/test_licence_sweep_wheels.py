# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The trials of D11 in the licence sweep harness
(``scripts/licence_sweep/_sweep_wheels.py``): a wheel root beside its
project, and an installed distribution taken as a wheel root; and the
search for the next licence file (``_sweep_search.py``) and the lines
proposed for each file read (``_sweep_lines.py``).

See also: ``test_licence_sweep_trials.py`` (the trials of D8),
``test_licence_sweep_records.py`` (the element records).
"""

from types import ModuleType
from typing import Any

import pytest

from tests.licence_sweep_shared import read as _read
from tests.licence_sweep_shared import row as _row

pytestmark = pytest.mark.platform


def _element(target: str, name: str = "p 1.0", **changes: Any) -> dict[str, Any]:
    record = {
        "record": "element",
        "id": f"{target} :: software_Package {name}",
        "target": target,
        "root": False,
        "declared": [],
        "concluded": [],
        "conflicts": [],
        "provenance": [],
    }
    return {**record, **changes}


def test_a_wheel_root_beside_its_project(sweep: dict[str, ModuleType]) -> None:
    wheels = sweep["_sweep_wheels"]

    def pair(name: str, wheel: dict[str, Any], project: dict[str, Any]) -> list[Any]:
        return [
            _element(f"case-wheel:{name}", root=True, **wheel),
            _element(f"case-project:{name}", root=True, **project),
        ]

    mit = {"declared": ["MIT"]}
    found = wheels.cases_trial(
        [
            *pair("silent", {}, mit),
            *pair("agrees", mit, {**mit, "concluded": ["MIT"]}),
            *pair("differs", mit, {**mit, "concluded": ["ISC"], "conflicts": ["x"]}),
            *pair("only-conflict", {}, {"conflicts": ["x"]}),
            *pair("same", mit, mit),
            *pair("restated", mit, {"declared": ["ISC"]}),
            # One way only, not a root, not a case: not listed.
            _element("case-wheel:alone", root=True),
            _element("case-wheel:silent", name="dep 1.0", declared=["ISC"]),
            _element("fixture:x", root=True),
        ]
    )
    assert {
        move: [line.split(":")[0] for line in lines] for move, lines in found.items()
    } == {
        "differs otherwise": ["restated"],
        "gains a conflict": ["differs"],
        "gains a conflict only": ["only-conflict"],
        "gains a licence": ["silent"],
        "gains or changes a concluded licence": ["agrees"],
        "the same as the project": ["same"],
    }
    assert found["gains a conflict"] == [
        "differs: declared=MIT concluded=- conflicts=0"
        " -> declared=MIT concluded=ISC conflicts=1"
    ]


def _dist(dist: str, path: str, expression: str = "", **more: Any) -> dict[str, Any]:
    shown = f"site-packages/{dist}-1.0.dist-info/{path}"
    rows = [_row(expression, 1.0, 1.0, **more)] if expression else []
    reading = {"expression": expression} if expression else {}
    record = _read(shown, rows, **reading)
    return {**record, "kind": "dist", "dist": dist, "version": "1.0"}


def test_an_installed_distribution_as_a_wheel_root(
    sweep: dict[str, ModuleType],
) -> None:
    wheels = sweep["_sweep_wheels"]
    from_file = {
        "role": "declared",
        "value": "MIT",
        "on": "rel",
        "keys": {"file": "LICENSE"},
    }

    def states(name: str, *declared: str, **more: Any) -> dict[str, Any]:
        return _element("env:installed", f"{name} 1.0", declared=list(declared), **more)

    records = [
        states("agrees", "MIT"),
        _dist("agrees", "licenses/LICENSE", "mit"),
        states("variant", "LGPL-3.0-or-later"),
        _dist("variant", "LICENSE", "LGPL-3.0-only", same_text=["LGPL-3.0-or-later"]),
        states("term", "MIT OR Apache-2.0"),
        _dist("term", "licenses/LICENSE-MIT", "MIT"),
        # The worst file decides; the deep one is a bundled part's.
        states("My.Bundle", "MIT"),
        _dist("my_bundle", "licenses/LICENSE", "MIT"),
        _dist("my_bundle", "licenses/src/vendor/x/LICENSE", "ISC"),
        states("prose", "MIT"),
        _dist("prose", "licenses/AUTHORS", "ISC"),
        states("notice", "MIT"),
        _dist("notice", "licenses/LICENSE"),
        # Declared from its file today: the metadata itself states none.
        states("silent", "MIT", provenance=[from_file]),
        _dist("silent", "licenses/LICENSE", "MIT"),
        states("two", "LicenseRef-loom-text-0123456789abcdef"),
        _dist("two", "licenses/LICENSE", "MIT"),
        _dist("two", "licenses/COPYING", "ISC"),
        states("empty"),
        _dist("empty", "licenses/NOTICE"),
        states("bare", "MIT"),
        # The root of the environment and another target: not listed.
        states("root", "MIT", root=True),
        _element("fixture:x", "agrees 1.0", declared=["ISC"]),
    ]

    def names(rule: str) -> dict[str, list[str]]:
        found = wheels.distributions_trial(records, rule)
        assert list(found) == list(wheels.OUTCOMES)
        return {k: [line.split(" ")[0] for line in v] for k, v in found.items() if v}

    every, top, named = (names(rule) for rule in wheels.FILE_RULES)
    assert every == {
        "states an id, a file reads as another: a conflict": ["My.Bundle", "prose"],
        "states an id, a file reads as one term of it": ["term"],
        "states an id, a file reads as its other variant": ["variant"],
        "states an id, every id read agrees": ["agrees"],
        "states an id, no file gives an id": ["notice"],
        "states no id, the files give one id: gains a licence": ["silent"],
        "states no id, the files give several ids": ["two"],
        "states no id, no file gives an id": ["empty"],
        "no licence file under this rule": ["bare"],
    }
    conflict = "states an id, a file reads as another: a conflict"
    agrees = "states an id, every id read agrees"
    assert (top[conflict], top[agrees]) == (["prose"], ["My.Bundle", "agrees"])
    assert conflict not in named
    assert named["no licence file under this rule"] == ["bare", "prose"]
    lines = wheels.distributions_trial(records, "every licence file")
    assert lines[conflict][0] == (
        "My.Bundle 1.0: stated=MIT LICENSE=MIT src/vendor/x/LICENSE=ISC"
    )
    assert lines["states an id, no file gives an id"] == [
        "notice 1.0: stated=MIT LICENSE=none"
    ]
    assert list(wheels.wheel_trials(records))[0] == (
        "a wheel root read as its project is (D11)"
    )


def test_the_search_for_the_next_licence_file(sweep: dict[str, ModuleType]) -> None:
    search = sweep["_sweep_search"]
    far, near = _row("RPL-1.1", 0.74, 0.74), _row("MIT", 0.84, 0.8)
    tie = [_row("MIT", 1.0, 1.0), _row("ISC", 1.0, 1.0)]

    def sdist(path: str, rows: list[dict[str, Any]], **reading: Any) -> dict[str, Any]:
        return {**_read(f"s.tar.gz!s-1/{path}", rows, **reading), "kind": "sdist"}

    def given(dist: str, path: str, **changes: Any) -> dict[str, Any]:
        return {**_dist(dist, f"licenses/{path}"), **changes}

    files = [
        # In path order: prose, a notice, then the id.
        _dist("a", "licenses/AUTHORS"),
        given(
            "a",
            "COPYING",
            rows=[_row("MIT", 1.0, 1.0)],
            readings={"": {"notice": "MIT"}},
        ),
        _dist("a", "licenses/LICENSE", "MIT"),
        # Several texts end the search; the id behind is lost today.
        given("b", "LICENSE", readings={"": {"several": ["MIT", "ISC"]}}),
        _dist("b", "licenses/LICENSE.x", "ISC"),
        # Every kind passed over, then two ids.
        given("c", "A", rows=tie),
        given("c", "B", rows=[near]),
        given("c", "C", rows=[far]),
        given("c", "D", chars=99),
        given("c", "E", rows=[_row("MIT", 1.0, 0.9)]),
        _dist("c", "licenses/F", "mit"),
        _dist("c", "licenses/G", "ISC"),
        # One file: no search. No id at all: nothing to lose.
        _dist("d", "licenses/LICENSE", "MIT"),
        _dist("e", "licenses/AUTHORS"),
        _dist("e", "licenses/NOTICE"),
        # The project route: by its order of names, root files only.
        sdist("LICENSE.txt", [_row("ISC", 1.0, 1.0)], expression="ISC"),
        sdist("COPYING", [_row("MIT", 1.0, 1.0)], expression="MIT"),
        sdist("LICENSE", [far]),
        sdist("vendor/LICENSE", [_row("X11", 1.0, 1.0)], expression="X11"),
        sdist("NOTICE", [_row("X11", 1.0, 1.0)], expression="X11"),
        {**_dist("p", "licenses/LICENSE", "MIT"), "kind": "probe"},
    ]
    found = search.search_trial(files)
    assert found["two files or more"] == [
        "a 1.0: AUTHORS=no row COPYING=a notice LICENSE=MIT -> MIT",
        "b 1.0: LICENSE=several texts LICENSE.x=ISC -> -",
        "c 1.0: A=a tie B=a near miss C=under the gate D=short E=nothing"
        " F=mit G=ISC -> mit",
        "e 1.0: AUTHORS=no row NOTICE=no row -> -",
        "s.tar.gz: LICENSE=under the gate LICENSE.txt=ISC COPYING=MIT -> ISC",
    ]
    roots = {
        key: [line.split(":")[0] for line in lines]
        for key, lines in found.items()
        if key != "two files or more"
    }
    assert roots == {
        "an id is found after: a notice": ["a 1.0"],
        "an id is found after: a tie": ["c 1.0"],
        "an id is found after: a near miss": ["c 1.0"],
        "an id is found after: under the gate": ["c 1.0", "s.tar.gz"],
        "an id is found after: no row": ["a 1.0"],
        "an id is found after: short": ["c 1.0"],
        "an id is found after: nothing": ["c 1.0"],
        "an id stands behind a file of several texts": ["b 1.0"],
        "the files give more than one id": ["c 1.0", "s.tar.gz"],
    }


def test_the_lines_proposed_for_each_licence_file_read(
    sweep: dict[str, ModuleType],
) -> None:
    lines = sweep["_sweep_lines"]

    def target(name: str, kind: str, files: int, *stderr: str) -> dict[str, Any]:
        return {
            "record": "target",
            "id": name,
            "kind": kind,
            "licence_files": ["LICENSE", "COPYING", "NOTICE"][:files],
            "stderr": list(stderr),
        }

    from_file = {"role": "declared", "value": "MIT", "on": "rel", "keys": {"file": "x"}}
    records = [
        target("p", "project", 1, "INFO: a", "WARNING: b", "ERROR: c", "detail"),
        target("w", "wheel", 0),
        target("s", "sdist", 3),
        target("env:installed", "env", 0, "INFO: a"),
        # States an id itself: the dependency route reads no file today.
        _element("env:installed", "a 1.0", declared=["MIT"]),
        _dist("a", "licenses/AUTHORS"),
        _dist("a", "licenses/LICENSE", "MIT"),
        _dist("a", "licenses/vendor/LICENSE", "ISC"),
        # States none: read today, up to the file of several texts.
        _element("env:installed", "My.B 1.0", declared=["MIT"], provenance=[from_file]),
        {**_dist("my_b", "LICENSE"), "readings": {"": {"several": ["MIT", "ISC"]}}},
        _dist("my_b", "NOTICE", "MIT"),
        _element("env:installed", "root 1.0", root=True),
        _element("fixture:x", "a 1.0"),
    ]
    roots, dependencies = lines.line_trials(records).values()
    assert roots == {
        "a root with 0 licence file(s)": ["w: today=0"],
        "a root with 1 licence file(s)": ["p: today=2"],
        "a root with 3 licence file(s)": ["s: today=0"],
    }
    every, searched, today = lines.DEPENDENCY_RULES
    assert dependencies[every] == [
        "a 1.0: AUTHORS=no row",
        "a 1.0: LICENSE=MIT",
        "a 1.0: vendor/LICENSE=ISC",
        "my_b 1.0: LICENSE=several texts",
        "my_b 1.0: NOTICE=MIT",
    ]
    assert dependencies[searched] == [*dependencies[every][:2], dependencies[every][3]]
    assert dependencies[today] == ["my_b 1.0: LICENSE=several texts"]
    assert {k: len(v) for k, v in dependencies.items() if "gives" in k} == {
        "every licence file, gives: an id": 3,
        "every licence file, gives: no row": 1,
        "every licence file, gives: several texts": 1,
    }
