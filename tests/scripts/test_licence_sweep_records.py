# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The records of the licence sweep harness (``scripts/licence_sweep``):
what it reads off an SBOM, the diff of two trees' records and the
counters.

See also: ``test_licence_sweep.py`` (the corpus, the manifest and a real
run), ``test_licence_sweep_trials.py`` (the trials and file counters).
"""

import hashlib
import json
from types import ModuleType
from typing import Any

import pytest

from tests.licence_sweep_shared import file_record as _file
from tests.licence_sweep_shared import read as _read
from tests.licence_sweep_shared import row as _row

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


def _claims_graph(licence: Any, *outcomes: str) -> dict[str, Any]:
    """The graph with a fields/2 statement on ``b``: *licence* its licence
    claims, *outcomes* its source outcomes."""
    graph = _graph()
    statement = {
        "field": {"license": licence, "name": {"source": "x"}},
        "legacy": {"license_concluded": {"rule": "single-text"}},
        "source_outcome": list(outcomes),
    }
    graph["@graph"].append(_annotation("b", statement))
    return graph


def test_claims_and_source_outcomes_of_a_version_2_statement_are_read(
    sweep: dict[str, ModuleType],
) -> None:
    first = {"source": "LICENSE", "agrees": [{"source": "a"}, "b"]}
    several = [first, {"source": "codemeta.json", "agrees": []}]
    read = sweep["_sweep_sbom"].element_records
    record = read("t", _claims_graph(several, "Source: NOTICE", "Source: COPYING"))[1]
    own = [p for p in record["provenance"] if p["on"] == "element"]
    own.sort(key=lambda p: (p["field"], p.get("place", 0)))
    keys = {"source": "LICENSE", "agrees.0.source": "a", "agrees.1.source": "b"}
    assert [(p["field"], p.get("place"), p["keys"]) for p in own] == [
        ("license", 0, keys),
        ("license", 1, {"source": "codemeta.json", "agrees": "[]"}),
        ("license_concluded", None, {"rule": "single-text"}),
    ]
    assert record["outcomes"] == ["Source: NOTICE", "Source: COPYING"]
    (one,) = [
        p
        for p in read("t", _claims_graph(first))[1]["provenance"]
        if (p["on"], p["field"]) == ("element", "license")
    ]
    assert (one["keys"], "place" in one) == (keys, False)


def test_another_order_of_claims_and_an_outcome_are_moves(
    sweep: dict[str, ModuleType],
) -> None:
    read, diff = sweep["_sweep_sbom"].element_records, sweep["_sweep_diff"].diff_records
    claims = [{"source": "a"}, {"source": "b"}]
    base = read("t", _claims_graph(claims, "Source: NOTICE"))
    assert not diff(base, read("t", _claims_graph(claims, "Source: NOTICE")))
    turned = read("t", _claims_graph(claims[::-1], "Source: NOTICE"))
    assert list(diff(base, turned)) == ["provenance value changed"]
    moves = diff(base, read("t", _claims_graph(claims, "Source: COPYING")))
    assert list(moves) == ["source outcome gained", "source outcome lost"]


@pytest.mark.parametrize(
    ("subject", "statement", "owner", "kind"),
    [
        ("c", {"source_outcome": ["x"]}, "c", "record gained"),
        ("c", {"field": {"license": {"source": "A"}}}, "c", "record gained"),
        ("R2", {"source_outcome": ["x"]}, "a", "source outcome gained"),
        ("MIT", {"source_outcome": ["x"]}, "a b", "source outcome gained"),
        ("c", {"source_outcome": []}, "", ""),
        ("c", {"field": {"name": {"source": "A"}}}, "", ""),
    ],
    ids=["outcome", "claim", "relationship", "licence", "empty", "other-field"],
)
def test_an_annotation_is_a_move_of_the_element_it_is_about(
    sweep: dict[str, ModuleType],
    subject: str,
    statement: dict[str, Any],
    owner: str,
    kind: str,
) -> None:
    """``c`` has no licence relationship."""
    read, diff = sweep["_sweep_sbom"].element_records, sweep["_sweep_diff"].diff_records
    graph = _graph()
    package = {"type": "software_Package", "spdxId": NS + "c", "name": "c"}
    graph["@graph"].append(package)
    base = read("t", graph)
    graph["@graph"].append(_annotation(subject, statement))
    moves = diff(base, read("t", graph))
    found = {m["id"].split()[3] for m in moves.get(kind, [])}
    assert (found, list(moves)) == (set(owner.split()), [kind] if kind else [])


def test_the_claims_of_two_annotations_of_one_field_are_all_read(
    sweep: dict[str, ModuleType],
) -> None:
    read, diff = sweep["_sweep_sbom"].element_records, sweep["_sweep_diff"].diff_records
    one, two = _graph(), _graph()
    claims = [{"field": {"license": {"source": s}}} for s in "AB"]
    one["@graph"].append(_annotation("b", claims[0]))
    two["@graph"] += [_annotation("b", claim) for claim in claims]
    (move,) = diff(read("t", one), read("t", two))["provenance key changed"]
    gained = [t for t in move["after"] if t not in move["before"]]
    assert gained == [["declared", "element.license[1]", "source"]]


@pytest.mark.parametrize("held", ["text", ["text"], []])
def test_a_licence_field_that_is_no_claim_is_no_entry(
    sweep: dict[str, ModuleType], held: Any
) -> None:
    record = sweep["_sweep_sbom"].element_records("t", _claims_graph(held))[1]
    fields = {p["field"] for p in record["provenance"] if p["on"] == "element"}
    assert fields == {"license_concluded"}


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


@pytest.mark.parametrize(
    ("before", "after", "lost"),
    [
        ({"declared": ["MIT"]}, {"declared": []}, True),
        ({"declared": [], "concluded": ["MIT"]}, {"declared": []}, True),
        ({"declared": ["MIT"]}, None, True),  # the record itself is gone
        ({"declared": ["MIT"]}, {"declared": [], "concluded": ["MIT"]}, False),
        ({"declared": ["MIT", "ISC"]}, {"declared": ["ISC"]}, False),
        ({"declared": []}, {"declared": []}, False),
    ],
    ids=["declared", "concluded", "record", "moved", "one-of-two", "none"],
)
def test_an_element_that_loses_its_last_licence_is_named(
    sweep: dict[str, ModuleType],
    before: dict[str, Any],
    after: dict[str, Any] | None,
    lost: bool,
) -> None:
    empty: dict[str, Any] = {"declared": [], "concluded": []}
    base = [_element(**{**empty, **before})]
    head = [_file()] + ([] if after is None else [_element(**{**empty, **after})])
    found = sweep["_sweep_diff"].lost_licences(base, head)
    assert found == ([base[0]["id"]] if lost else [])


def _target(**changes: Any) -> dict[str, Any]:
    record = {
        "record": "target",
        "id": "t",
        "kind": "wheel",
        "error": None,
        "licence_files": [],
        "network_attempts": 0,
        "stderr": ["INFO: a", "INFO: a"],
        "sbom_sha256": "0" * 64,
    }
    return {**record, **changes}


def test_file_target_and_record_moves(sweep: dict[str, ModuleType]) -> None:
    module = sweep["_sweep_diff"]
    meta = {"record": "meta", "id": "tree", "pitloom_version": "1"}
    base = [meta, _file(), _target(), _element()]
    head = [
        {**meta, "pitloom_version": "2"},  # which pitloom ran is never a move
        _file(readings={"": {"notice": "MIT"}, "MIT": {"expression": "MIT"}}, chars=6),
        _target(
            stderr=["INFO: a", "WARNING: b"], error="ValueError: x", sbom_sha256=None
        ),
        _element(id="t :: q"),
    ]
    moves = module.diff_records(base, head)
    assert list(moves) == [
        "record gained",
        "record lost",
        "stderr line changed",
        "sbom bytes changed",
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
    assert "     7  moves in all" in text
    document = moves["sbom bytes changed"][0]
    assert (document["before"], document["after"]) == ("0" * 64, None)
    # The document alone moved: no licence fact, no line.
    other = module.diff_records([_target()], [_target(sbom_sha256="1" * 64)])
    assert list(other) == ["sbom bytes changed"]
    # The same lines in another order.
    lines = [_target(stderr=order) for order in (["INFO: a", "INFO: b"],) * 2]
    assert not module.diff_records(lines[:1], lines[1:])
    turned = [_target(stderr=["INFO: b", "INFO: a"])]
    assert list(module.diff_records(lines[:1], turned)) == ["stderr order changed"]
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


def test_the_digest_of_a_document_ignores_the_machine_path(
    sweep: dict[str, ModuleType],
) -> None:
    """Two trees that write one document from two working folders give
    one digest; another document, another; no document, none."""
    digest = sweep["_sweep_run"].sbom_digest
    base = digest('{"p": "/w/base/x"}', [("/w/base", "<work>")])
    head = digest('{"p": "/w/head/x"}', [("/w/head", "<work>")])
    assert base == head == hashlib.sha256(b'{"p": "<work>/x"}').hexdigest()
    assert digest('{"p": "/w/head/y"}', [("/w/head", "<work>")]) != base
    assert digest('{"p": "/w/base/x"}', []) != base
    assert digest(None, [("/w/base", "<work>")]) is None
