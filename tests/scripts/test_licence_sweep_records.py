# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The records of the licence sweep harness (``scripts/licence_sweep``):
what it reads off an SBOM, the diff of two trees' records and the
counters.

See also: ``test_licence_sweep.py`` (the corpus, the manifest and a real
run).
"""

import json
from types import ModuleType
from typing import Any

import pytest

pytestmark = pytest.mark.platform

NS = "https://example.org/doc#"


def _annotation(subject: str, statement: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "Annotation",
        "subject": NS + subject,
        "statement": json.dumps(statement),
    }


def _graph() -> dict[str, Any]:
    """Two packages share ``MIT``; ``a`` is the root and has a concluded
    licence, a conflict and provenance in all three places."""

    def relation(number: int, kind: str, source: str, licence: str) -> dict[str, Any]:
        return {
            "type": "Relationship",
            "spdxId": f"{NS}R{number}",
            "relationshipType": kind,
            "from": NS + source,
            "to": [NS + licence],
        }

    def licence(name: str) -> dict[str, Any]:
        return {
            "type": "simplelicensing_LicenseExpression",
            "spdxId": NS + name,
            "simplelicensing_licenseExpression": name,
        }

    def package(name: str) -> dict[str, Any]:
        return {
            "type": "software_Package",
            "spdxId": NS + name,
            "name": name,
            "software_packageVersion": "1.0",
        }

    conflict = {
        "kind": "conflict",
        "field": "license",
        "candidates": [
            {"role": "detected", "value": "ISC", "source": "LICENSE"},
            {"role": "declared", "value": "MIT", "source": "pyproject.toml"},
        ],
    }
    return {
        "@graph": [
            {"type": "software_Sbom", "rootElement": [NS + "a"]},
            package("a"),
            package("b"),
            licence("MIT"),
            licence("ISC"),
            relation(1, "hasDeclaredLicense", "a", "MIT"),
            relation(2, "hasConcludedLicense", "a", "ISC"),
            relation(3, "hasDeclaredLicense", "b", "MIT"),
            relation(4, "dependsOn", "a", "b"),
            _annotation("a", conflict),
            _annotation(
                "a", {"fields": {"license_concluded": {"rule": "single-text"}}}
            ),
            _annotation("R3", {"fields": {"license": {"file": "x" * 200}}}),
            _annotation("MIT", {"fields": {"license": {"source": "metadata"}}}),
            _annotation("b", {"fields": {"name": {"source": "metadata"}}}),
        ]
    }


def test_element_records_read_licences_conflicts_and_provenance(
    sweep: dict[str, ModuleType],
) -> None:
    first, second = sweep["_sweep_sbom"].element_records("t", _graph())
    assert first["id"] == "t :: software_Package a 1.0"
    assert (first["root"], second["root"]) == (True, False)
    assert (first["declared"], first["concluded"]) == (["MIT"], ["ISC"])
    assert first["conflicts"] == [
        "declared=MIT <- pyproject.toml || detected=ISC <- LICENSE"
    ]
    where = {(p["role"], p["on"], p["field"], p["shared"]) for p in first["provenance"]}
    assert where == {
        ("declared", "licence", "license", 2),
        ("concluded", "element", "license_concluded", 1),
    }
    on_rel = [p for p in second["provenance"] if p["on"] == "rel"]
    # A long value is written as its digest and length: no text in a record.
    assert on_rel[0]["keys"]["file"].startswith("sha256:")
    assert on_rel[0]["keys"]["file"].endswith("/200")


def test_a_root_with_no_licence_still_has_a_record(
    sweep: dict[str, ModuleType],
) -> None:
    graph = _graph()
    graph["@graph"] = [n for n in graph["@graph"] if n["type"] != "Relationship"]
    records = sweep["_sweep_sbom"].element_records("t", graph)
    assert [(r["id"], r["declared"]) for r in records] == [
        ("t :: software_Package a 1.0", [])
    ]


def _element(**changes: Any) -> dict[str, Any]:
    entry = {
        "role": "declared",
        "value": "MIT",
        "on": "rel",
        "field": "license",
        "shared": 1,
        "keys": {"rule": "single-text"},
    }
    record = {
        "record": "element",
        "id": "t :: p",
        "target": "t",
        "root": True,
        "declared": ["MIT"],
        "concluded": [],
        "conflicts": [],
        "provenance": [entry],
    }
    return {**record, **changes}


def _keys(**keys: str) -> list[dict[str, Any]]:
    return [{**_element()["provenance"][0], "keys": keys}]


@pytest.mark.parametrize(
    ("changes", "kinds"),
    [
        ({"declared": ["GPL-2.0"]}, ["declared changed"]),
        ({"concluded": ["MIT"]}, ["concluded gained"]),
        ({"conflicts": ["x"]}, ["conflict gained"]),
        ({"provenance": _keys(rule="sole-statement")}, ["provenance value changed"]),
        ({"provenance": _keys(method="read")}, ["provenance key changed"]),
        ({"provenance": []}, ["provenance key changed"]),
        ({"root": False}, ["root changed"]),
        (
            {"declared": ["ISC"], "concluded": ["ISC"], "conflicts": ["x"]},
            ["declared changed", "concluded gained", "conflict gained"],
        ),
    ],
)
def test_each_move_of_an_element_has_its_kind(
    sweep: dict[str, ModuleType], changes: dict[str, Any], kinds: list[str]
) -> None:
    diff = sweep["_sweep_diff"].diff_records
    base, head = _element(), _element(**changes)
    assert base != head  # the input did change
    assert list(diff([base], [head])) == kinds
    assert not diff([head], [head])
    # The mirror: what was gained one way is lost the other.
    back = [kind.replace("gained", "lost") for kind in kinds]
    assert list(diff([head], [base])) == back


def test_concluded_and_conflict_moves_both_ways(sweep: dict[str, ModuleType]) -> None:
    diff = sweep["_sweep_diff"].diff_records
    was = _element(concluded=["MIT"], conflicts=["a", "b"])
    now = _element(concluded=["ISC"], conflicts=["b", "c"])
    moves = diff([was], [now])
    assert list(moves) == ["concluded changed", "conflict gained", "conflict lost"]
    assert moves["conflict lost"][0]["before"] == ["a"]
    assert moves["conflict gained"][0]["after"] == ["c"]


def _file(**changes: Any) -> dict[str, Any]:
    record = {
        "record": "file",
        "id": "f",
        "kind": "fixture",
        "dist": "",
        "version": "",
        "sha256": "0" * 64,
        "readings": {"": {"expression": "MIT"}, "MIT": {"expression": "MIT"}},
        "rows": [],
        "row_count": 0,
        "best_similarity": None,
        "held": None,
        "tag": None,
        "warnings": [],
        "chars": 5,
    }
    return {**record, **changes}


def _target(**changes: Any) -> dict[str, Any]:
    record = {
        "record": "target",
        "id": "t",
        "kind": "wheel",
        "error": None,
        "licence_files": [],
        "network_attempts": 0,
        "stderr": ["INFO: a", "INFO: a"],
    }
    return {**record, **changes}


def test_file_target_and_record_moves(sweep: dict[str, ModuleType]) -> None:
    module = sweep["_sweep_diff"]
    meta = {"record": "meta", "id": "tree", "pitloom_version": "1"}
    base = [meta, _file(), _target(), _element()]
    head = [
        {**meta, "pitloom_version": "2"},  # which pitloom ran is never a move
        _file(readings={"": {"notice": "MIT"}, "MIT": {"expression": "MIT"}}, chars=6),
        _target(stderr=["INFO: a", "WARNING: b"], error="ValueError: x"),
        _element(id="t :: q"),
    ]
    moves = module.diff_records(base, head)
    assert list(moves) == [
        "record gained",
        "record lost",
        "stderr line changed",
        "outcome changed",
        "reading changed",
        "detection changed",
    ]
    # Only the stated value that moved, and a repeated line counted once each.
    assert moves["reading changed"][0]["before"] == {"": {"expression": "MIT"}}
    line = moves["stderr line changed"][0]
    assert (line["before"], line["after"]) == (["INFO: a"], ["WARNING: b"])
    text = module.render_diff(moves, meta, head[0])
    assert "     1  reading changed" in text and "     0  declared changed" in text
    assert "     6  moves in all" in text
    assert module.diff_records(base, base) == {}
    with pytest.raises(sweep["_sweep_corpus"].SweepError, match="share the id"):
        module.diff_records([_file(), _file()], [])
    stripped = _file(strip={"removed": 1, "chars": 9, "row_count": 0, "rows": []})
    assert list(module.diff_records([_file()], [stripped])) == ["detection changed"]


def test_repeated_names_are_numbered_by_what_they_state(
    sweep: dict[str, ModuleType],
) -> None:
    """Two trees that mint other ids for two packages of one name give
    each the same number: the licence decides, not the id."""

    def document(first: str, second: str) -> dict[str, Any]:
        graph: list[dict[str, Any]] = []
        for spdx_id, licence in ((first, "MIT"), (second, "ISC")):
            graph.append({"type": "software_Package", "spdxId": spdx_id, "name": "p"})
            graph.append(
                {
                    "type": "Relationship",
                    "spdxId": f"{spdx_id}-rel",
                    "relationshipType": "hasDeclaredLicense",
                    "from": spdx_id,
                    "to": [NS + licence],
                }
            )
        return {"@graph": graph}

    records = sweep["_sweep_sbom"].element_records
    one, other = records("t", document("a", "b")), records("t", document("b", "a"))
    assert one == other
    assert [(r["id"], r["declared"]) for r in one] == [
        ("t :: software_Package p #1", ["ISC"]),
        ("t :: software_Package p #2", ["MIT"]),
    ]


def test_paths_of_the_machine_are_masked(sweep: dict[str, ModuleType]) -> None:
    run = sweep["_sweep_run"]
    masks = [("C:\\w", "<work>"), ("C:\\w\\src", "<tree>/src"), ("", "<never>")]
    # A home that is only a root (a container's) would replace every separator.
    masks += [("/", "<home>"), ("D:\\", "<home>"), ("b", "<one>")]
    text = "WARNING: DIR=C:\\w\\src\\a and C:/w/b D:\\z"
    assert run.mask(text, masks) == "WARNING: DIR=<tree>/src\\a and <work>/b D:\\z"
    deep = run.mask_deep({"C:\\w": ["C:\\w\\x", 3, None]}, masks)
    assert deep == {"C:\\w": ["<work>\\x", 3, None]}
    stderr = "INFO: a\nTraceback\n  INFO: b\nERROR: c\r\nWARNING: d"
    assert run.tagged_lines(stderr) == ["INFO: a", "ERROR: c", "WARNING: d"]


def _row(
    expression: str, score: float, similarity: float, **more: Any
) -> dict[str, Any]:
    row = {"expression": expression, "score": score, "similarity": similarity}
    return {
        "coverage": 1.0,
        "same_text": None,
        "texts": None,
        "method": "text",
        **row,
        **more,
    }


def _read(name: str, rows: list[dict[str, Any]], **reading: Any) -> dict[str, Any]:
    similar = [r["similarity"] for r in rows]
    more = {"dist": "", "version": "", "kind": "fixture"}
    return _file(
        id=name,
        sha256=name * 64,
        rows=rows,
        chars=500,
        best_similarity=max(similar, default=None),
        readings={"": reading},
        **more,
    )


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


def test_rule_x_and_the_route_of_a_file_that_matches_nothing(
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
    alone = trials.strip_trial(files, alone=True)
    assert alone["0.93"] == [
        "Apache-2.0 0.93 before=0.92 coverage=0.05 removed=1 tied=- b"
    ]
    assert alone["0.95"] == alone["1.0"] == []
    tied = trials.strip_trial(files, alone=False)
    assert tied["1.0"] == [
        "Apache-2.0 1.0 before=0.92 coverage=0.05 removed=1 tied=FSL-1.1-ALv2 a"
    ]
    assert len(tied["0.9"]) == 2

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


def test_element_counters(sweep: dict[str, ModuleType]) -> None:
    counters = sweep["_sweep_counters"]
    dist = {"kind": "dist", "dist": "My_Pkg", "version": "1.0"}
    twin = _row("LGPL-3.0-only", 1.0, 1.0, same_text=["LGPL-3.0-or-later"])
    from_file = {**_element()["provenance"][0], "keys": {"file": "LICENSE"}}
    records = [
        {
            **_read(
                "site-packages/x/licenses/LICENSE", [twin], expression="LGPL-3.0-only"
            ),
            **dist,
        },
        {
            **_read(
                "site-packages/x/licenses/a/b/LICENSE",
                [_row("MIT", 1.0, 1.0)],
                expression="MIT",
            ),
            **dist,
        },
        _element(
            id="env:installed :: software_Package my-pkg 1.0",
            target="env:installed",
            declared=["LGPL-3.0-or-later"],
            provenance=[],
        ),
        # Read from its file, not stated by the metadata: not compared.
        _element(
            id="env:installed :: software_Package other 1.0",
            target="env:installed",
            provenance=[from_file],
        ),
        _target(id="w1", licence_files=["licenses/LICENSE"]),
        _target(id="w2", licence_files=[]),
        _element(id="w1 :: p", target="w1", declared=[]),
        _element(id="w2 :: p", target="w2", declared=[]),
        _element(
            id="x :: p",
            target="x",
            declared=["GPL-2.0-only WITH Classpath-exception-2.0"],
            concluded=["GPL-2.0-only"],
        ),
    ]
    lists = counters.counters(records)["lists"]
    against = lists["metadata states an SPDX licence, a file reads as another"]
    assert [(r["read"], r["twin"], r["top"]) for r in against] == [
        ("LGPL-3.0-only", True, True),
        ("MIT", False, False),
    ]
    wheels = lists["wheel root with a licence file and no licence"]
    assert [r["id"] for r in wheels] == ["w1 :: p"]
    assert [r["id"] for r in lists["only one side has a WITH"]] == ["x :: p"]
