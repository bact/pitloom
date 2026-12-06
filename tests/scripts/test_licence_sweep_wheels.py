# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The trials of D11 in the licence sweep harness
(``scripts/licence_sweep/_sweep_wheels.py``): a wheel root beside its
project, and an installed distribution taken as a wheel root.

See also: ``test_licence_sweep_trials.py`` (the trials of D8),
``test_licence_sweep_search.py`` (the search and the lines).
"""

from types import ModuleType
from typing import Any

import pytest

from tests.licence_sweep_shared import dist as _dist
from tests.licence_sweep_shared import element as _element
from tests.licence_sweep_shared import row as _row

pytestmark = pytest.mark.platform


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
    twin = [_row("LGPL-3.0-only", 1.0, 1.0, same_text=["LGPL-3.0-or-later"])]

    def states(name: str, *declared: str, **more: Any) -> dict[str, Any]:
        return _element("env:installed", f"{name} 1.0", declared=list(declared), **more)

    records = [
        states("agrees", "MIT"),
        _dist("agrees", "licenses/LICENSE", "mit", listed=0),
        states("variant", "LGPL-3.0-or-later"),
        _dist("variant", "LICENSE", "LGPL-3.0-only", rows=twin),
        states("term", "MIT OR Apache-2.0"),
        _dist("term", "licenses/LICENSE-MIT", "MIT"),
        # The worst file decides; the one a folder down is a bundled
        # part's, and no field names it.
        states("My.Bundle", "MIT"),
        _dist("my_bundle", "licenses/LICENSE", "MIT", listed=0),
        _dist("my_bundle", "licenses/licenses/x.txt", "ISC", listed=-2),
        states("prose", "MIT"),
        _dist("prose", "licenses/AUTHORS", "ISC", listed=0),
        states("notice", "MIT"),
        _dist("notice", "licenses/LICENSE"),
        # Declared from its file today: the metadata itself states none.
        states("silent", "MIT", provenance=[from_file]),
        _dist("silent", "licenses/LICENSE", "MIT"),
        _dist("silent", "licenses/COPYING", "mit"),
        states("two", "LicenseRef-loom-text-0123456789abcdef"),
        _dist("two", "licenses/LICENSE", "MIT"),
        _dist("two", "licenses/COPYING", "ISC"),
        states("empty"),
        _dist("empty", "licenses/NOTICE"),
        states("bare", "MIT"),
        # Another release's file is not this one's.
        states("other", "MIT"),
        _dist("other", "licenses/LICENSE", "ISC", version="2.0"),
        # The root of the environment and another target: not listed.
        states("root", "MIT", root=True),
        _element("fixture:x", "agrees 1.0", declared=["ISC"]),
    ]

    def names(rule: str) -> dict[str, list[str]]:
        found = wheels.distributions_trial(records, rule)
        assert list(found) == list(wheels.OUTCOMES)
        return {k: [line.split(" ")[0] for line in v] for k, v in found.items() if v}

    every, listed, top, named = (names(rule) for rule in wheels.FILE_RULES)
    conflict = "states an id, a file reads as another: a conflict"
    agrees = "states an id, every id read agrees"
    none = "no licence file under this rule"
    assert every == {
        conflict: ["My.Bundle", "prose"],
        "states an id, a file reads as one term of it": ["term"],
        "states an id, a file reads as its other variant alone": ["variant"],
        agrees: ["agrees"],
        "states an id, no file gives an id": ["notice"],
        "states no id, the files give one id: gains a licence": ["silent"],
        "states no id, the files give several ids": ["two"],
        "states no id, no file gives an id": ["empty"],
        none: ["bare", "other"],
    }
    assert listed == {
        conflict: ["prose"],
        agrees: ["My.Bundle", "agrees"],
        none: ["bare", "empty", "notice", "other", "silent", "term", "two", "variant"],
    }
    assert (top[conflict], top[agrees]) == (["prose"], ["My.Bundle", "agrees"])
    assert conflict not in named
    assert named[none] == ["bare", "other", "prose"]
    lines = wheels.distributions_trial(records, "every licence file")
    assert lines[conflict][0] == (
        "My.Bundle 1.0: stated=MIT LICENSE=MIT licenses/x.txt=ISC"
    )
    assert lines["states an id, no file gives an id"] == [
        "notice 1.0: stated=MIT LICENSE=none"
    ]
    assert list(wheels.wheel_trials(records))[0] == (
        "a wheel root read as its project is (D11)"
    )
