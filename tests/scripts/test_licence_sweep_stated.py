# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The trials of the licence sweep harness that read a root's files
with its stated licence (``scripts/licence_sweep/_sweep_stated.py``):
the search beside what is stated, and the rules that join the files.

See also: ``test_licence_sweep_search.py`` (the search, nothing
stated), ``test_licence_sweep_wheels.py`` (each file read alone).
"""

import email
import importlib.metadata
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from licenseid import get_default_db_path

import pitloom
from pitloom.assemble.spdx3._deps_license_files import _UNNAMED_KINDS
from pitloom.extract._core_metadata_license import core_metadata_license_with_source
from pitloom.extract._license import classify_license
from pitloom.extract._license_entries import file_origin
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

    def on_licence(package: str) -> dict[str, Any]:
        keys = {"file": "x", "package": package}
        return {"role": "declared", "value": "MIT", "on": "licence", "keys": keys}

    concluded = {**from_file, "role": "concluded"}
    records = [
        _states("My.One", "MIT", provenance=[concluded]),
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
        # Read from its own file onto a licence element: not stated. The
        # same element under another package states it.
        _states("My_Text", "MIT", provenance=[on_licence("my.text")]),
        _dist("my_text", "LICENSE"),
        _states("shares", "MIT", provenance=[on_licence("my-text")]),
        _dist("shares", "LICENSE"),
        # Words stated, kept as a text: the id beside it is the file's,
        # though the shared licence element names another package.
        _states(
            "worded",
            "MIT",
            "LicenseRef-loom-text-0123456789abcdef",
            provenance=[{**on_licence("shares"), "keys": {"package": "shares"}}],
        ),
        _dist("worded", "LICENSE"),
        _states("two", "MIT", "ISC"),
        _dist("two", "LICENSE"),
        # ``UNKNOWN`` states nothing; a custom id of its own is stated.
        _states("unknown", "expandedlicensing_NoAssertionLicense"),
        _dist("unknown", "LICENSE"),
        _states("custom", "LicenseRef-Proprietary"),
        _dist("custom", "LICENSE"),
        # No licence in its metadata: the id is its file's, though no
        # provenance says so (another package states the same id).
        _states("Bare.One", "MIT"),
        _dist("bare_one", "LICENSE", claims=False),
        {**_dist("my_one", "licenses/COPYING"), "kind": "sdist"},
    ]
    assert sweep["_sweep_stated"].stated_of(records) == {
        "site-packages/custom-1.0.dist-info/LICENSE": "LicenseRef-Proprietary",
        "site-packages/my_one-1.0.dist-info/licenses/LICENSE": "MIT",
        "site-packages/my_one-1.0.dist-info/licenses/NOTICE": "MIT",
        "site-packages/shares-1.0.dist-info/LICENSE": "MIT",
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
        # One expression, its terms in another order; not another operator.
        _states("turned", "MIT OR Apache-2.0"),
        _dist("turned", "LICENSE", line="apache-2.0 OR MIT", chars=17),
        _states("anded", "MIT OR Apache-2.0"),
        _dist("anded", "LICENSE", line="Apache-2.0 AND MIT", chars=18),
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
        # Two expressions stated: one of them is enough.
        _states("both", "ISC", "MIT"),
        _dist("both", "LICENSE", "MIT"),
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
        "states an id, the search ends with one term of it": ["anded", "term"],
        "states an id, the search ends with it": ["agrees", "both", "turned"],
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

    notice = {"": {"notice": "MIT"}}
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
        # With the licence stated a notice gives its id, and a file of
        # several texts is read as other texts.
        _states("owned", "MIT AND ISC AND X11"),
        at("owned", 0, "A", readings=notice, own=_own("x", expression="MIT")),
        at("owned", 1, "B", "ISC"),
        at(
            "owned",
            2,
            "C",
            readings=_SEVERAL,
            own=_own("x", several=["ISC", "X11", "X11"]),
        ),
        # Nothing stated and several texts first: no first id.
        _states("quiet"),
        at("quiet", 0, "LICENSE", readings=_SEVERAL),
        at("quiet", 1, "A", "ISC"),
        at("quiet", 2, "B", "X11"),
        # The root of the environment is no dependency.
        _states("rooted", "MIT", root=True),
        at("rooted", 0, "LICENSE", "MIT"),
        at("rooted", 1, "COPYING", "ISC"),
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
        f"{first}: {some}": [
            "dual 1.0: stated=MIT OR Apache-2.0 joined=mit",
            "owned 1.0: stated=MIT AND ISC AND X11 joined=MIT",
        ],
        f"{first}: {none}": [
            "quiet 1.0: stated=- joined=-",
            "texts 1.0: stated=MIT AND ISC AND X11 joined=-",
        ],
        f"{first}: {unstated}": ["silent 1.0: stated=- joined=MIT"],
        f"{top}: {whole}": [
            "bundle 1.0: stated=MIT joined=MIT",
            "dual 1.0: stated=MIT OR Apache-2.0 joined=mit+Apache-2.0",
        ],
        f"{top}: {some}": [
            "owned 1.0: stated=MIT AND ISC AND X11 joined=MIT+ISC",
            "texts 1.0: stated=MIT AND ISC AND X11 joined=ISC",
        ],
        f"{top}: {unstated}": [
            "quiet 1.0: stated=- joined=ISC+X11",
            "silent 1.0: stated=- joined=MIT+ISC",
        ],
        f"{every}: {whole}": [
            "dual 1.0: stated=MIT OR Apache-2.0 joined=mit+Apache-2.0"
        ],
        f"{every}: {some}": [
            "owned 1.0: stated=MIT AND ISC AND X11 joined=MIT+ISC",
            "texts 1.0: stated=MIT AND ISC AND X11 joined=ISC",
        ],
        f"{every}: {other}": ["bundle 1.0: stated=MIT joined=MIT+ISC"],
        f"{every}: {unstated}": [
            "quiet 1.0: stated=- joined=ISC+X11",
            "silent 1.0: stated=- joined=MIT+ISC",
        ],
        f"{texts}: {whole}": [
            "dual 1.0: stated=MIT OR Apache-2.0 joined=mit+Apache-2.0",
            "owned 1.0: stated=MIT AND ISC AND X11 joined=MIT+ISC+X11",
        ],
        f"{texts}: {some}": ["texts 1.0: stated=MIT AND ISC AND X11 joined=MIT+ISC"],
        f"{texts}: {other}": ["bundle 1.0: stated=MIT joined=MIT+ISC"],
        f"{texts}: {unstated}": [
            "quiet 1.0: stated=- joined=MIT+ISC+X11",
            "silent 1.0: stated=- joined=MIT+ISC",
        ],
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
    second = "tests/fixtures/license-texts/attrs-26.1.0-LICENSE"
    wanted = {shown: "LGPL-2.1-or-later", second: "MIT", "no/such/file": "MIT"}
    assert run.read_stated(tree, plan, tmp_path, wanted) == {
        shown: {
            "stated": "LGPL-2.1-or-later",
            "reading": {"expression": "LGPL-2.1-or-later", "rule": "stated-twin"},
        },
        second: {
            "stated": "MIT",
            "reading": {"expression": "MIT", "rule": "single-text"},
        },
    }
    # A worker that imported another tree's pitloom fails the run.
    with pytest.raises(run.SweepError, match="head: pitloom came from"):
        run.read_stated(run.Tree("head", tmp_path / "tree"), plan, tmp_path, wanted)


def test_the_records_of_a_tree_get_their_stated_reading(
    sweep: dict[str, ModuleType], scripts_dir: Path, tmp_path: Path
) -> None:
    if not Path(get_default_db_path()).is_file():
        pytest.skip("licenseid database not built -- run 'licenseid update'")
    run = sweep["_sweep_run"]
    repo = scripts_dir.parent
    # A real installed file, so the worker finds it in its own corpus.
    entry = next(
        found
        for found, _ in sweep["_sweep_corpus"].dist_files()
        if found.dist == "pytest" and found.shown.endswith("/LICENSE")
    )
    version = importlib.metadata.version("pytest")
    mine = _dist("pytest", "x", "MIT", version=version, id=entry.shown)
    records = [
        _element("env:installed", f"pytest {version}", declared=["MIT"]),
        mine,
        _dist("other", "LICENSE", "MIT"),
        {"record": "target", "id": entry.shown},
    ]
    run.attach_stated(run.Tree("base", repo), run.Plan(repo), tmp_path, records)
    assert mine["own"]["stated"] == "MIT"
    assert mine["own"]["reading"]["expression"] == "MIT"
    assert ["own" in record for record in records] == [False, True, False, False]


def test_the_reading_with_the_stated_licence_moves_as_a_reading(
    sweep: dict[str, ModuleType],
) -> None:
    before = _dist("a", "LICENSE", "MIT", own=_own("MIT", expression="MIT"))
    after = {**before, "own": _own("MIT", notice="MIT")}
    moves = sweep["_sweep_diff"].diff_records([before], [after])
    assert list(moves) == ["reading changed"]
    assert moves["reading changed"][0]["after"] == {"(own)": _own("MIT", notice="MIT")}
    assert not sweep["_sweep_diff"].diff_records([before], [dict(before)])


def test_what_the_metadata_states_is_what_pitloom_reads_no_file_for(
    sweep: dict[str, ModuleType],
) -> None:
    """``from_metadata`` beside Pitloom's own test, for every installed
    distribution: the dependency route reads the licence files where the
    Core Metadata names no SPDX licence. One whose ``License`` is a text
    can state an id all the same (the licence's whole text, or a classifier
    beside it)."""
    if not Path(get_default_db_path()).is_file():
        pytest.skip("licenseid database not built -- run 'licenseid update'")
    counters, corpus = sweep["_sweep_counters"], sweep["_sweep_corpus"]
    silent = frozenset(
        (counters.pep503(file.dist), file.version)
        for file, _ in corpus.dist_files()
        if not file.claims
    )
    sbom = json.loads(pitloom.generate_env_sbom(offline=True))
    ours = {}
    for record in sweep["_sweep_sbom"].element_records("env:installed", sbom):
        words = record["id"].split(" :: ", 1)[1].split(" ")
        if len(words) == 3 and not record["root"]:
            key = (counters.pep503(words[1]), words[2])
            ours[key] = bool(counters.from_metadata(record, silent))
    theirs = {}
    texts = set()
    for found in importlib.metadata.distributions():
        if "Name" not in found.metadata:
            continue
        stated = core_metadata_license_with_source(found.metadata, file_origin("s"))[0]
        kind = classify_license(stated, warn=False)
        version = corpus.header(found.metadata, "Version")
        key = (counters.pep503(found.metadata["Name"]), version)
        theirs[key] = kind is not None and kind.kind not in _UNNAMED_KINDS
        if kind is not None and kind.kind == "text":
            texts.add(key)
    assert len(ours) > 20 and False in ours.values() and True in ours.values()
    moved = {key for key, mine in ours.items() if mine != theirs[key]}
    assert moved <= texts and all(ours[key] for key in moved)


@pytest.mark.parametrize(
    ("headers", "claims"),
    [
        ("", False),
        ("License: UNKNOWN\n", False),
        ("License:  \nLicense-Expression: noassertion\n", False),
        ("License-File: LICENSE\n", False),
        ("License: BSD\n", True),
        ("License-Expression: MIT\n", True),
        ("License: UNKNOWN\nClassifier: License :: Public Domain\n", True),
        ("License: UNKNOWN\nClassifier: License :: OSI Approved\n", False),
        ("Classifier: License :: OSI Approved :: MIT License\n", True),
        ("Classifier: License :: \n", False),
        ("Classifier: Topic :: License :: x\n", False),
        ("Classifier: Licenses :: x\n", False),
    ],
    ids=[
        "none",
        "unknown",
        "blank",
        "file",
        "words",
        "expression",
        "classifier",
        "category",
        "approved",
        "empty",
        "topic",
        "prefix",
    ],
)
def test_whether_the_metadata_names_a_licence(
    sweep: dict[str, ModuleType], headers: str, claims: bool
) -> None:
    metadata = email.message_from_string(f"Name: x\n{headers}")
    assert sweep["_sweep_corpus"].claims_licence(metadata) is claims
