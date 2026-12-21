# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A relationship stated twice in a merge is amended, not dropped: one kept
(the lowest id) with the other's comment and references, or both kept when
another property holds two values; the same whatever the input order, on
``loom merge`` (library and CLI) and on a project build (library, CLI, hook).

See also: :mod:`pitloom.assemble.spdx3._fragments_relationships` (the rule)
and tests/assemble/test_fragments_surfaces.py (the project surfaces).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom, generate_project_sbom
from tests._license_graph import fragment_graph
from tests.assemble.embed_surfaces_shared import demo_project, run_cli
from tests.extract.conftest import make_hook

pytestmark = pytest.mark.platform

_BASE = "https://example.org/base"
_FRAG = "https://example.org/frag"
_KEPT = f"{_BASE}#Relationship-1"
_OTHER = f"{_FRAG}#Relationship-9"
_NOTE = "derived from the base by further training"
_CODE = "relationship-conflict"
_NO_ASSERTION = "noAssertion"


def _edge(spdx_id: str, **extra: Any) -> dict[str, Any]:
    edge = {
        "type": "Relationship",
        "spdxId": spdx_id,
        "from": f"{_BASE}#model",
        "to": [f"{_BASE}#base"],
        "relationshipType": "descendantOf",
    }
    return edge | extra


def _note(subject: str) -> dict[str, Any]:
    return {
        "type": "Annotation",
        "spdxId": f"{_FRAG}#Annotation-1",
        "subject": subject,
        "annotationType": "other",
        "statement": "a note on the edge",
    }


def _base(*edges: dict[str, Any]) -> dict[str, Any]:
    models = [
        {"type": "ai_AIPackage", "spdxId": f"{_BASE}#{n}", "name": n}
        for n in ("model", "base")
    ]
    return fragment_graph([*models, *edges], _BASE)


def _merge_lib(directory: Path, _mp: pytest.MonkeyPatch) -> str:
    return generate_merged_sbom(directory)


def _merge_cli(directory: Path, mp: pytest.MonkeyPatch) -> str:
    out = directory.parent / f"{directory.name}.out.json"
    run_cli(["merge", str(directory), "-o", str(out)], mp)
    return out.read_text(encoding="utf-8")


_MERGES: dict[str, Callable[[Path, pytest.MonkeyPatch], str]] = {
    "lib": _merge_lib,
    "cli": _merge_cli,
}


def _merged(
    tmp: Path,
    base: dict[str, Any],
    fragment: dict[str, Any],
    mp: pytest.MonkeyPatch,
    surface: str = "lib",
) -> dict[str, str]:
    """``loom merge`` of *base* and *fragment* in both file orders: each
    order's output. The document id derives from the file names, so the
    two differ there; their relationships must not (:func:`_same`)."""
    outputs = {}
    for order, names in (("ab", ("a", "b")), ("ba", ("b", "a"))):
        directory = tmp / order
        directory.mkdir()
        for name, doc in zip(names, (base, fragment), strict=True):
            (directory / f"{name}.json").write_text(json.dumps(doc), encoding="utf-8")
        outputs[order] = _MERGES[surface](directory, mp)
    return outputs


def _same(outputs: dict[str, str]) -> str:
    """The ``ab`` output, once its relationships and note are those of
    ``ba``."""
    ab, ba = outputs["ab"], outputs["ba"]
    assert _relationships(ab) == _relationships(ba)
    notes = [s for s in (ab, ba) if f"{_FRAG}#Annotation-1" in s]
    assert len({json.dumps(_annotation(s)) for s in notes}) <= 1
    return ab


def _relationships(sbom: str) -> list[dict[str, Any]]:
    graph = json.loads(sbom)["@graph"]
    return sorted(
        (e for e in graph if e["type"].endswith("Relationship")),
        key=lambda e: str(e["spdxId"]),
    )


def _annotation(sbom: str) -> dict[str, Any]:
    graph = json.loads(sbom)["@graph"]
    found: dict[str, Any] = next(
        e for e in graph if e.get("spdxId") == f"{_FRAG}#Annotation-1"
    )
    return found


def _coded(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == _CODE
    ]


@pytest.fixture(autouse=True, name="_pinned")
def pinned_fixture(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")


@pytest.mark.parametrize("surface", sorted(_MERGES))
def test_a_fragment_amends_the_base_edge_with_its_comment_and_notes(
    surface: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fragment = fragment_graph([_edge(_OTHER, comment=_NOTE), _note(_OTHER)], _FRAG)
    with caplog.at_level(logging.INFO):
        outputs = _merged(tmp_path, _base(_edge(_KEPT)), fragment, monkeypatch, surface)
    sbom = _same(outputs)
    assert [(e["spdxId"], e.get("comment")) for e in _relationships(sbom)] == [
        (_KEPT, _NOTE)
    ]
    assert _annotation(sbom)["subject"] == _KEPT
    assert not _coded(caplog)  # one comment: nothing joined


@pytest.mark.parametrize(
    ("extras", "expected", "lines"),
    [
        pytest.param(
            ({"comment": "first"}, {"comment": "second"}),
            [(_KEPT, {"comment": "first; second"})],
            [
                "also stated as https://example.org/frag#Relationship-9 with "
                "another comment; one kept, both comments on it"
            ],
            id="two-comments",
        ),
        pytest.param(
            ({"comment": "first"}, {}),
            [(_KEPT, {"comment": "first"})],
            [],
            id="base-comment-only",
        ),
        pytest.param(
            ({"comment": "same"}, {"comment": "same"}),
            [(_KEPT, {"comment": "same"})],
            [],
            id="one-comment-twice",
        ),
        pytest.param(
            ({"completeness": _NO_ASSERTION}, {"completeness": "complete"}),
            [(_KEPT, {"completeness": "complete"})],
            [],
            id="no-assertion-yields",
        ),
        pytest.param(
            ({"completeness": "complete"}, {"completeness": _NO_ASSERTION}),
            [(_KEPT, {"completeness": "complete"})],
            [],
            id="no-assertion-yields-later",
        ),
        pytest.param(
            (
                {"completeness": _NO_ASSERTION, "name": "n"},
                {"completeness": _NO_ASSERTION, "name": "n"},
            ),
            [(_KEPT, {"completeness": _NO_ASSERTION})],
            [],
            id="equal-values",
        ),
        pytest.param(
            ({}, {"completeness": _NO_ASSERTION, "startTime": "2026-01-01T00:00:00Z"}),
            [
                (
                    _KEPT,
                    {
                        "completeness": _NO_ASSERTION,
                        "startTime": "2026-01-01T00:00:00Z",
                    },
                )
            ],
            [],
            id="absent-filled",
        ),
        pytest.param(
            ({"completeness": "complete"}, {"completeness": "incomplete"}),
            [
                (_KEPT, {"completeness": "complete"}),
                (_OTHER, {"completeness": "incomplete"}),
            ],
            [
                "also stated as https://example.org/frag#Relationship-9 with "
                "another completeness; both kept"
            ],
            id="complete-incomplete",
        ),
        pytest.param(
            (
                {"endTime": "2026-01-01T00:00:00Z"},
                {"endTime": "2026-02-01T00:00:00Z", "comment": "x"},
            ),
            [
                (_KEPT, {"endTime": "2026-01-01T00:00:00Z"}),
                (_OTHER, {"endTime": "2026-02-01T00:00:00Z", "comment": "x"}),
            ],
            ["another endTime; both kept"],
            id="two-end-times",
        ),
        pytest.param(
            ({"description": "d1"}, {"description": "d2"}),
            [(_KEPT, {}), (_OTHER, {})],
            ["another description; both kept"],
            id="two-descriptions",
        ),
        pytest.param(
            (
                {"to": [f"{_BASE}#base", f"{_BASE}#model"]},
                {"to": [f"{_BASE}#model", f"{_BASE}#base"], "comment": "x"},
            ),
            [(_KEPT, {"comment": "x"})],
            [],
            id="to-in-another-order",
        ),
    ],
)
def test_two_statements_of_one_edge(
    extras: tuple[dict[str, Any], dict[str, Any]],
    expected: list[tuple[str, dict[str, Any]]],
    lines: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    base_extra, frag_extra = extras
    base = _base(_edge(_KEPT, **base_extra))
    fragment = fragment_graph([_edge(_OTHER, **frag_extra)], _FRAG)
    with caplog.at_level(logging.INFO):
        outputs = _merged(tmp_path, base, fragment, monkeypatch)
    got = _relationships(_same(outputs))
    assert [e["spdxId"] for e in got] == [spdx_id for spdx_id, _ in expected]
    for edge, (_, fields) in zip(got, expected, strict=True):
        keys = ("comment", "completeness", "startTime", "endTime")
        assert {k: edge[k] for k in keys if k in edge} == fields
    said = _coded(caplog)
    assert len(said) == 2 * len(lines)  # once per input order
    for line in lines:
        assert all(line in text for text in said)
        assert said[0].startswith(f"Merge: ELEMENT={_KEPT}: relationship ")


@pytest.mark.parametrize(
    ("first", "second"),
    [
        pytest.param(
            {"type": "LifecycleScopedRelationship", "scope": "build"},
            {"type": "LifecycleScopedRelationship", "scope": "runtime"},
            id="two-scopes",
        ),
        pytest.param(
            {},
            {"type": "LifecycleScopedRelationship", "scope": "build"},
            id="two-classes",
        ),
        pytest.param(
            {},
            {"type": "LifecycleScopedRelationship"},
            id="two-classes-no-scope",
        ),
    ],
)
def test_another_scope_or_class_is_another_statement(
    first: dict[str, Any],
    second: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    base = _base(_edge(_KEPT, **first))
    fragment = fragment_graph([_edge(_OTHER, **second)], _FRAG)
    with caplog.at_level(logging.INFO):
        outputs = _merged(tmp_path, base, fragment, monkeypatch)
    assert [e["spdxId"] for e in _relationships(_same(outputs))] == [_KEPT, _OTHER]
    assert not _coded(caplog)


def test_three_statements_fold_to_the_lowest_id_in_id_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = _base(_edge(_KEPT, comment="one"))
    fragment = fragment_graph(
        [
            _edge(f"{_FRAG}#Relationship-8", comment="three"),
            _edge(_OTHER, comment="two"),
            _note(_OTHER),
        ],
        _FRAG,
    )
    outputs = _merged(tmp_path, base, fragment, monkeypatch)
    sbom = _same(outputs)
    assert [(e["spdxId"], e["comment"]) for e in _relationships(sbom)] == [
        (_KEPT, "one; three; two")
    ]
    assert _annotation(sbom)["subject"] == _KEPT


def test_list_properties_are_united(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def ids(*names: str) -> dict[str, Any]:
        return {
            "externalIdentifier": [
                {
                    "type": "ExternalIdentifier",
                    "externalIdentifierType": "other",
                    "identifier": name,
                }
                for name in names
            ]
        }

    base = _base(_edge(_KEPT, **ids("x", "y")))
    fragment = fragment_graph([_edge(_OTHER, **ids("y", "z"))], _FRAG)
    (edge,) = _relationships(_same(_merged(tmp_path, base, fragment, monkeypatch)))
    assert [e["identifier"] for e in edge["externalIdentifier"]] == ["x", "y", "z"]


# The project surfaces: a fragment restates an edge of the project's own SBOM.


def _project_lib(_tmp: Path, project: Path, _mp: pytest.MonkeyPatch) -> str:
    return generate_project_sbom(project, offline=True)


def _project_cli(tmp: Path, project: Path, mp: pytest.MonkeyPatch) -> str:
    out = tmp / "out.spdx3.json"
    run_cli(["project", str(project), "--offline", "-o", str(out)], mp)
    return out.read_text(encoding="utf-8")


def _project_hook(_tmp: Path, project: Path, _mp: pytest.MonkeyPatch) -> str:
    hook = make_hook(str(project), {})
    build_data: dict[str, Any] = {}
    hook.initialize("standard", build_data)
    try:
        return Path(build_data["sbom_files"][0]).read_text(encoding="utf-8")
    finally:
        hook.finalize("standard", build_data, "")


_PROJECT_SURFACES: dict[str, Callable[[Path, Path, pytest.MonkeyPatch], str]] = {
    "lib": _project_lib,
    "cli-project": _project_cli,
    "hook": _project_hook,
}


def _restating_fragment(sbom: str) -> tuple[dict[str, Any], str]:
    """A fragment restating the first relationship of *sbom* with a comment
    and a note on it, and that relationship's id."""
    edge = _relationships(sbom)[0]
    assert "comment" not in edge
    restated = {
        k: edge[k]
        for k in ("type", "from", "to", "relationshipType", "scope")
        if k in edge
    } | {"spdxId": _OTHER, "comment": _NOTE}
    return fragment_graph([restated, _note(_OTHER)], _FRAG), edge["spdxId"]


@pytest.mark.parametrize("surface", sorted(_PROJECT_SURFACES))
def test_a_project_fragment_amends_the_project_edge(
    surface: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = _PROJECT_SURFACES[surface]
    earlier = run(tmp_path / "a", demo_project(tmp_path / "a"), monkeypatch)
    fragment, kept = _restating_fragment(earlier)
    project = demo_project(
        tmp_path / "b", '\n[tool.pitloom.fragment]\nfiles = ["frag.spdx3.json"]\n'
    )
    (project / "frag.spdx3.json").write_text(json.dumps(fragment), encoding="utf-8")
    sbom = run(tmp_path / "b", project, monkeypatch)
    before = {e["spdxId"]: e for e in _relationships(earlier)}
    after = {e["spdxId"]: e for e in _relationships(sbom)}
    assert after.keys() == before.keys()
    assert after[kept] == before[kept] | {"comment": _NOTE}
    assert _annotation(sbom)["subject"] == kept
