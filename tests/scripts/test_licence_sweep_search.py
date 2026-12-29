# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The search for the next licence file in the licence sweep harness
(``scripts/licence_sweep/_sweep_search.py``) and the lines proposed for
each file read (``_sweep_lines.py``); and the harness's copy of the
search beside Pitloom's own.

See also: ``test_licence_sweep_wheels.py`` (the trials of D11),
``test_licence_sweep_trials.py`` (the trials of D8).
"""

import hashlib
import importlib.metadata
from pathlib import Path, PurePosixPath
from types import ModuleType
from typing import Any
from unittest.mock import create_autospec

import pytest
from licenseid import LicenseDetector, get_default_db_path

from pitloom.assemble.spdx3._deps_license_files import dist_license_files
from pitloom.extract._license_detect import (
    _looks_like_spdx_license_expression,
    _looks_like_spdx_license_id,
)
from pitloom.extract._license_text_match import read_license_text
from pitloom.extract.copyright_notices import find_copyright_notices
from pitloom.extract.remote._hub_files import HubFiles
from pitloom.extract.remote._hub_outcomes import FileOutcomes
from pitloom.extract.remote.huggingface_fetch import _detect_license_from_hf_files
from tests.licence_sweep_shared import dist as _dist
from tests.licence_sweep_shared import element as _element
from tests.licence_sweep_shared import read as _read
from tests.licence_sweep_shared import row as _row

pytestmark = pytest.mark.platform

_TEXTS = Path(__file__).resolve().parents[1] / "fixtures" / "license-texts"
_PROSE = "The authors of this package are listed below, in no order.\n" * 4


def test_the_search_for_the_next_licence_file(sweep: dict[str, ModuleType]) -> None:
    search, gate = sweep["_sweep_search"], sweep["_sweep_trials"].GATE
    far, near = _row("RPL-1.1", 0.74, 0.74), _row("MIT", 0.84, 0.8)
    tie = [_row("MIT", 1.0, 1.0), _row("ISC", 1.0, 1.0)]
    several = {"": {"several": ["MIT", "ISC"]}}

    def sdist(path: str, rows: list[dict[str, Any]], **reading: Any) -> dict[str, Any]:
        return {**_read(f"s.tar.gz!s-1/{path}", rows, **reading), "kind": "sdist"}

    def at(name: str, place: int, path: str, *given: str, **more: Any) -> Any:
        return _dist(name, f"licenses/{path}", *given, listed=place, **more)

    files = [
        # In the order of the fields, not of the paths: prose, a notice
        # (its row at the gate), then the id.
        at("a", 2, "LICENSE", "MIT"),
        at("a", 0, "Z-AUTHORS"),
        at(
            "a",
            1,
            "COPYING",
            rows=[_row("MIT", gate, 1.0)],
            readings={"": {"notice": 1}},
        ),
        # Several texts end the search, short or not; the id behind is
        # lost today.
        at("b", 0, "LICENSE", readings=several, chars=50),
        at("b", 1, "LICENSE.x", "ISC"),
        # Every kind passed over, then two ids.
        at("c", 0, "A", rows=tie),
        at("c", 1, "B", rows=[near]),
        at("c", 2, "C", rows=[far]),
        at("c", 3, "D", chars=99),
        at("c", 4, "E", rows=[_row("MIT", gate, 0.9)]),
        at("c", 5, "F", chars=100),
        at("c", 6, "G", "mit"),
        at("c", 7, "H", "ISC"),
        # One file: no search. No id at all: nothing to lose.
        at("d", 0, "LICENSE", "MIT"),
        at("e", 0, "AUTHORS"),
        at("e", 1, "NOTICE"),
        at("f", 0, "LICENSE", readings=several),
        at("f", 1, "COPYING", readings=several),
        # One id, spelt two ways; and a file of one line that states one.
        at("g", 0, "LICENSE", "MIT"),
        at("g", 1, "COPYING", "mit"),
        at("h", 0, "LICENSE", line="Apache-2.0", chars=10),
        at("h", 1, "COPYING", "MIT"),
        # Fields that name no file here: the route reads none by name.
        _dist("m", "LICENSE", "MIT", listed=-2),
        _dist("m", "COPYING", "ISC", listed=-2),
        # No field: the root files the project route's names pick.
        _dist("n", "LICENSE.txt", "ISC"),
        _dist("n", "COPYING", "MIT"),
        _dist("n", "LICENSE"),
        _dist("n", "NOTICE", "X11"),
        _dist("n", "licenses/LICENSE", "X11"),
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
        "a 1.0: Z-AUTHORS=no row COPYING=a notice LICENSE=MIT -> MIT",
        "b 1.0: LICENSE=several texts LICENSE.x=ISC -> -",
        "c 1.0: A=a tie B=a near miss C=under the gate D=short E=nothing"
        " F=no row G=mit H=ISC -> mit",
        "e 1.0: AUTHORS=no row NOTICE=no row -> -",
        "f 1.0: LICENSE=several texts COPYING=several texts -> -",
        "g 1.0: LICENSE=MIT COPYING=mit -> MIT",
        "h 1.0: LICENSE=Apache-2.0 COPYING=MIT -> Apache-2.0",
        "n 1.0: LICENSE=no row LICENSE.txt=ISC COPYING=MIT -> ISC",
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
        "an id is found after: no row": ["a 1.0", "c 1.0", "n 1.0"],
        "an id is found after: short": ["c 1.0"],
        "an id is found after: nothing": ["c 1.0"],
        "an id stands behind a file of several texts": ["b 1.0"],
        "the files give more than one id": ["c 1.0", "h 1.0", "n 1.0", "s.tar.gz"],
    }


def test_the_lines_proposed_for_each_licence_file_read(
    sweep: dict[str, ModuleType],
) -> None:
    lines = sweep["_sweep_lines"]

    def target(name: str, kind: str, *files: str, stderr: Any = ()) -> dict[str, Any]:
        return {
            "record": "target",
            "id": name,
            "kind": kind,
            "licence_files": list(files),
            "stderr": list(stderr),
        }

    from_file = {"role": "declared", "value": "MIT", "on": "rel", "keys": {"file": "x"}}
    said = ("INFO: a", "WARNING: b", "ERROR: c", "detail")
    several = {"": {"several": ["MIT", "ISC"]}}
    records = [
        target("p", "project", "LICENSE", stderr=said),
        target("w", "wheel"),
        # Named as a licence file, not a name the project route reads.
        target("m", "wheel", "LICENSE-MIT"),
        target("s", "sdist", "LICENSE", "copying.txt", "NOTICE"),
        target("env:installed", "env", stderr=said[:1]),
        # States an id itself: the dependency route reads no file today.
        _element("env:installed", "a 1.0", declared=["MIT"]),
        _dist("a", "licenses/AUTHORS", listed=0),
        _dist("a", "licenses/LICENSE", "MIT", listed=1),
        _dist("a", "licenses/vendor/LICENSE", "ISC", listed=-2),
        # States none: read today, up to the file of several texts.
        _element("env:installed", "My.B 1.0", declared=["MIT"], provenance=[from_file]),
        _dist("my_b", "LICENSE", readings=several),
        _dist("my_b", "NOTICE", "MIT"),
        _dist("my_b", "COPYING", "MIT"),
        # The root of the environment is no dependency.
        _element("env:installed", "root 1.0", root=True),
        _dist("root", "LICENSE", "MIT"),
        _element("fixture:x", "a 1.0"),
    ]
    roots, dependencies = lines.line_trials(records).values()
    assert roots == {
        "a root with 0 file(s) the project route's names pick": [
            "m: kind=wheel named=1 today=0",
            "w: kind=wheel named=0 today=0",
        ],
        "a root with 1 file(s) the project route's names pick": [
            "p: kind=project named=1 today=2"
        ],
        "a root with 2 file(s) the project route's names pick": [
            "s: kind=sdist named=3 today=0"
        ],
        "the environment target": ["env:installed: kind=env named=0 today=1"],
    }
    every, searched, today = lines.DEPENDENCY_RULES
    assert dependencies[every] == [
        "a 1.0: AUTHORS=no row",
        "a 1.0: LICENSE=MIT",
        "a 1.0: vendor/LICENSE=ISC",
        "my_b 1.0: COPYING=MIT",
        "my_b 1.0: LICENSE=several texts",
        "my_b 1.0: NOTICE=MIT",
        "root 1.0: LICENSE=MIT",
    ]
    assert dependencies[searched] == [
        "a 1.0: AUTHORS=no row",
        "a 1.0: LICENSE=MIT",
        "my_b 1.0: LICENSE=several texts",
        "root 1.0: LICENSE=MIT",
    ]
    assert dependencies[today] == ["my_b 1.0: LICENSE=several texts"]
    assert {k: len(v) for k, v in dependencies.items() if "gives" in k} == {
        "every licence file, gives: an id": 5,
        "every licence file, gives: no row": 1,
        "every licence file, gives: several texts": 1,
    }


@pytest.mark.parametrize(
    "text",
    [
        "MIT",
        " GPL-3.0-or-later\n",
        "MIT OR Apache-2.0",
        "gpl-2.0 with Classpath-exception-2.0\n",
        "Licensed under the MIT licence.",
        "permission is granted and no warranty is given",
        "a" * 99,
        "a" * 100,
        "a " * 97 + "OR b",
        "a " * 98 + "OR b",
        "MIT\nApache-2.0",
        "MIT OR\nApache-2.0",
        "",
        " \n",
    ],
    ids=[
        "id",
        "id-padded",
        "expression",
        "with",
        "sentence",
        "and-in-a-sentence",
        "99",
        "100",
        "200",
        "202",
        "two-ids",
        "two-lines",
        "empty",
        "blank",
    ],
)
def test_a_one_line_statement_is_one_to_pitloom_too(
    sweep: dict[str, ModuleType], text: str
) -> None:
    ours = sweep["_sweep_search"].states_an_id(sweep["_sweep_files"].one_line(text))
    theirs = _looks_like_spdx_license_id(text) or _looks_like_spdx_license_expression(
        text
    )
    assert ours == theirs


def test_an_installed_distribution_is_read_in_pitlooms_order(
    sweep: dict[str, ModuleType],
) -> None:
    corpus, search = sweep["_sweep_corpus"], sweep["_sweep_search"]
    compared = []
    for found in importlib.metadata.distributions():
        fields = found.metadata.get_all("License-File") or []
        recorded = [
            PurePosixPath(PurePosixPath(f).as_posix()) for f in found.files or ()
        ]
        listed = corpus.listed_paths(recorded, fields)
        records = [
            {"id": f"x/{f.as_posix()}", "listed": listed.get(f, -2 if fields else -1)}
            for f in corpus.dist_licence_paths(recorded, listed)
        ]
        ours = [r["id"] for r in search.dist_route(records)]
        theirs = [
            f"x/{PurePosixPath(f).as_posix()}"
            for f in dist_license_files(found, fields)
        ]
        assert ours == theirs, found.metadata["Name"]
        compared.append(len(theirs))
    assert max(compared) >= 2


@pytest.fixture(name="record_of", scope="module")
def record_of_fixture() -> Any:
    """What makes the harness's file record of a text, with the real
    readers."""
    if not Path(get_default_db_path()).is_file():
        pytest.skip("licenseid database not built -- run 'licenseid update'")
    detector = LicenseDetector()

    def record_of(sweep: dict[str, ModuleType], name: str, text: str) -> Any:
        files, raw = sweep["_sweep_files"], text.encode()
        entry = sweep["_sweep_corpus"].CorpusFile(
            name, "fixture", hashlib.sha256(raw).hexdigest(), len(raw)
        )
        readers = files.Readers(read_license_text, detector, find_copyright_notices)
        return files.file_record(entry, raw, readers)

    return record_of


@pytest.mark.parametrize(
    ("texts", "ends"),
    [
        (["prose", "attrs-26.1.0-LICENSE", "six-1.17.0-LICENSE"], True),
        (["numpy-2.5.5-LICENSE", "attrs-26.1.0-LICENSE"], False),
        (["See the file LICENSE.", "astroid-4.3.2-LICENSE"], True),
        (["prose", "See the file LICENSE."], False),
    ],
    ids=["prose-first", "several-first", "short", "none"],
)
def test_the_search_ends_where_pitlooms_does(
    sweep: dict[str, ModuleType],
    record_of: Any,
    texts: list[str],
    ends: bool,
    tmp_path: Path,
) -> None:
    search = sweep["_sweep_search"]
    read = [
        _PROSE
        if t == "prose"
        else (_TEXTS / t).read_text("utf-8")
        if "-LICENSE" in t
        else t
        for t in texts
    ]
    for n, text in enumerate(read):
        (tmp_path / f"f{n}").write_bytes(text.encode())
    hub = create_autospec(HubFiles, instance=True)
    hub.outcomes, hub.asks_hub = FileOutcomes(), True
    hub.read.side_effect = lambda _model, name, **_kw: tmp_path / name
    names = [f"f{n}" for n in range(len(read))]
    theirs, _ = _detect_license_from_hf_files(hub, "o/m", license_files=names)
    records = [record_of(sweep, f"f{n}", text) for n, text in enumerate(read)]
    ours, _ = search.today([search.outcome(record) for record in records])
    assert ours == (theirs or "-")
    assert (ours != "-") == ends
