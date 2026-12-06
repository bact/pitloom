# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The trials of the licence sweep harness that read a root's files
with its stated licence (``scripts/licence_sweep/_sweep_stated.py``):
the search beside what is stated, and the rules that join the files.

See also: ``test_licence_sweep_search.py`` (the search, nothing
stated), ``test_licence_sweep_wheels.py`` (each file read alone).
"""

from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from licenseid import get_default_db_path

from tests.licence_sweep_shared import dist as _dist
from tests.licence_sweep_shared import element as _element

pytestmark = pytest.mark.platform

_SEVERAL = {"": {"several": ["MIT", "ISC"]}}


def _states(name: str, *declared: str, **more: Any) -> dict[str, Any]:
    return _element("env:installed", f"{name} 1.0", declared=list(declared), **more)


def _own(stated: str, **reading: Any) -> dict[str, Any]:
    return {"stated": stated, "reading": reading}


def _names(found: dict[str, list[str]]) -> dict[str, list[str]]:
    return {k: [line.split(" ")[0] for line in v] for k, v in found.items() if v}


def test_the_stated_licence_of_each_installed_file(
    sweep: dict[str, ModuleType],
) -> None:
    from_file = {"role": "declared", "value": "MIT", "on": "rel", "keys": {"file": "x"}}
    records = [
        _states("My.One", "MIT"),
        _dist("my_one", "licenses/LICENSE"),
        _dist("my_one", "licenses/NOTICE"),
        # Another release, a root, another target: not this one's.
        _dist("my_one", "licenses/LICENSE", version="2.0"),
        _states("root", "MIT", root=True),
        _dist("root", "LICENSE"),
        _element("fixture:x", "other 1.0", declared=["MIT"]),
        _dist("other", "LICENSE"),
        # None stated itself, or more than one: no one value to state.
        _states("silent", "MIT", provenance=[from_file]),
        _dist("silent", "LICENSE"),
        _states("two", "MIT", "ISC"),
        _dist("two", "LICENSE"),
        {**_dist("my_one", "licenses/COPYING"), "kind": "sdist"},
    ]
    assert sweep["_sweep_stated"].stated_of(records) == {
        "site-packages/my_one-1.0.dist-info/licenses/LICENSE": "MIT",
        "site-packages/my_one-1.0.dist-info/licenses/NOTICE": "MIT",
    }


def test_the_search_with_the_stated_licence(sweep: dict[str, ModuleType]) -> None:
    stated = sweep["_sweep_stated"]
    notice = {"": {"notice": "Apache-2.0"}}
    records = [
        # A notice alone; with the licence stated, its id.
        _states("Agrees", "apache-2.0"),
        _dist(
            "agrees",
            "LICENSE",
            readings=notice,
            own=_own("apache-2.0", expression="Apache-2.0"),
        ),
        # The first id decides, in the order of the fields.
        _states("other", "MIT"),
        _dist("other", "licenses/A", "ISC", listed=1),
        _dist("other", "licenses/B", "MIT", listed=2),
        _dist("other", "licenses/AUTHORS", listed=0),
        _states("term", "MIT OR Apache-2.0"),
        _dist("term", "LICENSE", "MIT"),
        _states("several", "MIT"),
        _dist("several", "licenses/A", readings=_SEVERAL, listed=0),
        _dist("several", "licenses/B", "MIT", listed=1),
        _states("none", "MIT"),
        _dist("none", "LICENSE", readings=notice),
        # A file, but none the route reads.
        _states("unread", "MIT"),
        _dist("unread", "licenses/LICENSE", "ISC"),
        _states("gains"),
        _dist("gains", "LICENSE", "MIT"),
        _states("still"),
        _dist("still", "LICENSE"),
        _states("bare"),
        _states("root", "MIT", root=True),
        _dist("root", "LICENSE", "ISC"),
    ]
    outcome = sweep["_sweep_search"].outcome
    assert (outcome(records[1]), outcome(records[1], own=True)) == (
        "a notice",
        "Apache-2.0",
    )
    found = stated.stated_search_trial(records)
    assert list(found) == list(stated.SEARCH_OUTCOMES)
    assert _names(found) == {
        "states an id, the search ends with another: a conflict": ["other"],
        "states an id, the search ends with one term of it": ["term"],
        "states an id, the search ends with it": ["agrees"],
        "states an id, the search ends at a file of several texts": ["several"],
        "states an id, no file read gives an id": ["none"],
        "states an id, the route reads no file": ["unread"],
        "states no id, the search ends with an id: gains a licence": ["gains"],
        "states no id, the search ends with none": ["still"],
        "states no id, the route reads no file": ["bare"],
    }
    assert found["states an id, the search ends with another: a conflict"] == [
        "other 1.0: stated=MIT AUTHORS=no row A=ISC B=MIT -> ISC"
    ]
    assert found["states no id, the route reads no file"] == ["bare 1.0: stated=- -> -"]


def test_the_rules_that_join_a_roots_files(sweep: dict[str, ModuleType]) -> None:
    stated = sweep["_sweep_stated"]

    def at(name: str, place: int, path: str, *given: str, **more: Any) -> Any:
        return _dist(name, f"licenses/{path}", *given, listed=place, **more)

    records = [
        _states("dual", "MIT OR Apache-2.0"),
        at("dual", 0, "LICENSE"),
        at("dual", 1, "LICENSE.MIT", "mit"),
        at("dual", 2, "LICENSE.APACHE", "Apache-2.0"),
        at("dual", 3, "COPYING", "MIT"),
        # A bundled part's file a folder down, and its id.
        _states("bundle", "MIT"),
        at("bundle", 0, "LICENSE", "MIT"),
        at("bundle", 1, "vendor/LICENSE", "ISC"),
        # Several texts first: today's search ends with none.
        _states("texts", "MIT AND ISC AND X11"),
        at("texts", 0, "LICENSE", readings=_SEVERAL),
        at("texts", 1, "COPYING", "ISC"),
        _states("silent"),
        at("silent", 0, "LICENSE", "MIT"),
        at("silent", 1, "COPYING", "ISC"),
        # One id however it is spelt, or one file: nothing to join.
        _states("one", "MIT"),
        at("one", 0, "LICENSE", "MIT"),
        at("one", 1, "COPYING", "mit"),
        _states("single", "MIT"),
        at(
            "single", 0, "LICENSE", readings=_SEVERAL, own=_own("MIT", expression="MIT")
        ),
    ]
    found = stated.join_trial(records)
    first, top, every, texts = stated.JOIN_RULES
    whole, some, other, none, unstated = stated.JOIN_OUTCOMES
    assert list(found) == [
        f"{r}: {o}" for r in stated.JOIN_RULES for o in stated.JOIN_OUTCOMES
    ]
    assert {k: v for k, v in found.items() if v} == {
        f"{first}: {whole}": ["bundle 1.0: stated=MIT joined=MIT"],
        f"{first}: {some}": ["dual 1.0: stated=MIT OR Apache-2.0 joined=mit"],
        f"{first}: {none}": ["texts 1.0: stated=MIT AND ISC AND X11 joined=-"],
        f"{first}: {unstated}": ["silent 1.0: stated=- joined=MIT"],
        f"{top}: {whole}": [
            "bundle 1.0: stated=MIT joined=MIT",
            "dual 1.0: stated=MIT OR Apache-2.0 joined=mit+Apache-2.0",
        ],
        f"{top}: {some}": ["texts 1.0: stated=MIT AND ISC AND X11 joined=ISC"],
        f"{top}: {unstated}": ["silent 1.0: stated=- joined=MIT+ISC"],
        f"{every}: {whole}": [
            "dual 1.0: stated=MIT OR Apache-2.0 joined=mit+Apache-2.0"
        ],
        f"{every}: {some}": ["texts 1.0: stated=MIT AND ISC AND X11 joined=ISC"],
        f"{every}: {other}": ["bundle 1.0: stated=MIT joined=MIT+ISC"],
        f"{every}: {unstated}": ["silent 1.0: stated=- joined=MIT+ISC"],
        f"{texts}: {whole}": [
            "dual 1.0: stated=MIT OR Apache-2.0 joined=mit+Apache-2.0"
        ],
        f"{texts}: {some}": ["texts 1.0: stated=MIT AND ISC AND X11 joined=MIT+ISC"],
        f"{texts}: {other}": ["bundle 1.0: stated=MIT joined=MIT+ISC"],
        f"{texts}: {unstated}": ["silent 1.0: stated=- joined=MIT+ISC"],
    }
    assert list(stated.stated_trials(records)) == [
        "the search with the stated licence (D11)",
        "rules that join a root's files (D11)",
    ]


def test_a_file_is_read_with_the_stated_licence_by_the_tree(
    sweep: dict[str, ModuleType], scripts_dir: Path, tmp_path: Path
) -> None:
    if not Path(get_default_db_path()).is_file():
        pytest.skip("licenseid database not built -- run 'licenseid update'")
    run = sweep["_sweep_run"]
    repo = scripts_dir.parent
    tree, plan = run.Tree("base", repo), run.Plan(repo)
    assert not run.read_stated(tree, plan, tmp_path, {})
    assert not list(tmp_path.iterdir())
    shown = "tests/fixtures/license-texts/astroid-4.3.2-LICENSE"
    wanted = {shown: "LGPL-2.1-or-later", "no/such/file": "MIT"}
    assert run.read_stated(tree, plan, tmp_path, wanted) == {
        shown: {
            "stated": "LGPL-2.1-or-later",
            "reading": {"expression": "LGPL-2.1-or-later", "rule": "stated-twin"},
        }
    }


def test_the_reading_with_the_stated_licence_moves_as_a_reading(
    sweep: dict[str, ModuleType],
) -> None:
    before = _dist("a", "LICENSE", "MIT", own=_own("MIT", expression="MIT"))
    after = {**before, "own": _own("MIT", notice="MIT")}
    moves = sweep["_sweep_diff"].diff_records([before], [after])
    assert list(moves) == ["reading changed"]
    assert moves["reading changed"][0]["after"] == {"(own)": _own("MIT", notice="MIT")}
    assert not sweep["_sweep_diff"].diff_records([before], [dict(before)])
