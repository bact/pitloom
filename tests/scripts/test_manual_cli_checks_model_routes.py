# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Check 3's comparison of one model as two routes write it
(``scripts/manual_cli_checks/_model_routes.py``): the facts, the
provenance comment and statements, the source outcomes, the run record
and the Sboms rooted at the model, as data; only the named route traits
are allowed (four on main), anything else fails.

See also: ``test_manual_cli_checks.py`` (the runner and its matrix).
"""

from __future__ import annotations

import dataclasses
import importlib
import json
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from pitloom.assemble.spdx3._provenance_comment import build_provenance_comment
from pitloom.core.claim import (
    FIELDS_SCHEMA_V2,
    Claim,
    SourceOutcome,
    SourceRef,
    claim_record,
    claim_text,
    outcome_string,
)

_WHEEL = "demo-0.1-py2.py3-none-any.whl"
_DOC = "https://x/d"
_MODEL = f"{_DOC}#AIPackage-tiny-1"
_FILE = f"{_DOC}#File-5"


@pytest.fixture(name="routes")
def routes_fixture(scripts_dir: Path) -> Iterator[ModuleType]:
    """``_model_routes``, loaded as the runner loads it."""
    checks_dir = str(scripts_dir / "manual_cli_checks")
    names = ("_harness", "_model_route_records", "_model_routes")
    saved = {name: sys.modules.pop(name, None) for name in names}
    sys.path.insert(0, checks_dir)
    try:
        yield importlib.import_module("_model_routes")
    finally:
        sys.path.remove(checks_dir)
        for name in names:
            sys.modules.pop(name, None)
            restore = saved[name]
            if restore is not None:
                sys.modules[name] = restore


def _source(wheel: bool, label: str = "tiny.safetensors") -> SourceRef:
    if wheel:
        return SourceRef(label=f"demo/{label}", kind="artifact-name", container=_WHEEL)
    return SourceRef(label=label, kind="artifact-name")


def _claim(wheel: bool) -> Claim:
    return Claim(
        field="name",
        source=_source(wheel),
        asserter="sbom-tool",
        method="synthesized",
        technique="file-name-stem",
        basis="inferred",
    )


def _outcome(wheel: bool) -> SourceOutcome:
    return SourceOutcome(
        source=_source(wheel), outcome="failed", reason="source-malformed"
    )


def _graph(wheel: bool, **change: Any) -> list[dict[str, Any]]:
    """One route's graph of the model ``tiny``, as the routes write it on
    main; *change* replaces a part: ``claim`` (comment and statement),
    ``statement_claim`` (the statement only), ``outcome``, ``setting``
    (the run record's), ``sboms`` (the sbomType of each Sbom rooted at
    the model), ``package_sbom`` (the sbomType of the package's Sbom),
    ``extra`` (one more statement on the model), ``bare`` (no provenance
    at all)."""
    claim = change.get("claim", _claim(wheel))
    outcome = change.get("outcome", _outcome(wheel))
    reader = "safe-only" if wheel else "all"
    setting = {"model_reader": reader, "x": "fixed", **change.get("setting", {})}
    statement = {
        "schema": FIELDS_SCHEMA_V2,
        "kind": "fields",
        "field": {"name": claim_record(change.get("statement_claim", claim))},
        "source_outcome": [outcome_string(outcome)],
    }
    comment = build_provenance_comment({"name": claim_text(claim)}, [outcome])
    graph: list[dict[str, Any]] = [
        {"type": "SpdxDocument", "spdxId": _DOC},
        {"type": "ai_AIPackage", "spdxId": _MODEL, "name": "tiny", "comment": comment},
        {"type": "Annotation", "subject": _MODEL, "statement": json.dumps(statement)},
        {
            "type": "Annotation",
            "subject": _DOC,
            "statement": json.dumps({"kind": "run", "setting": setting}),
        },
        {"type": "Annotation", "subject": _DOC, "statement": "plain text"},
        {"type": "software_File", "spdxId": _FILE, "name": "demo/tiny.safetensors"},
        {
            "type": "Relationship",
            "relationshipType": "contains",
            "from": _MODEL,
            "to": [_FILE],
        },
        {
            "type": "software_Sbom",
            "rootElement": [f"{_DOC}#Package-1"],
            "software_sbomType": change.get(
                "package_sbom", ["analyzed"] if wheel else ["build"]
            ),
        },
    ]
    if "extra" in change:
        extra = json.dumps(change["extra"])
        graph.append({"type": "Annotation", "subject": _MODEL, "statement": extra})
    if change.get("bare"):
        graph[1]["comment"] = "Parameter count: a note only."
        del graph[2]
    for types in change.get("sboms", [] if wheel else [["build"]]):
        graph.append(
            {
                "type": "software_Sbom",
                "rootElement": [_MODEL],
                "software_sbomType": types,
            }
        )
    return graph


def _check(routes: ModuleType, project: Any, wheel: Any) -> str:
    """The failure text of the check, ``""`` when it passes."""
    try:
        routes.expect_model_routes_agree(project, wheel, _WHEEL)
    except sys.modules["_harness"].CheckFailed as failed:
        return str(failed)
    return ""


def test_the_route_traits_alone_pass(routes: ModuleType) -> None:
    assert sorted(routes.ROUTE_TRAITS) == [
        "bare-file-name",
        "build-sbom-type",
        "model-build-sbom",
        "wheel-container",
        "wheel-safe-readers",
    ]
    assert _check(routes, _graph(False), _graph(True)) == ""


def _moved(claim: Claim, label: str, container: str | None) -> Claim:
    assert claim.source is not None
    source = dataclasses.replace(claim.source, label=label, container=container)
    return dataclasses.replace(claim, source=source)


#: Each difference beyond the traits, made on one route ("project" or
#: "wheel"), and the text the failure holds. The old check read the comment
#: lines only: it missed every case marked so, and saw an outcome as text.
_DIFFERENCES: dict[str, tuple[str, dict[str, Any], str]] = {
    # Missed by the comment-only check: a statement, the run record, Sboms.
    "statement-claim": (
        "wheel",
        {"statement_claim": dataclasses.replace(_claim(True), basis="declared")},
        "statement field name: entries differ",
    ),
    "run-setting": ("wheel", {"setting": {"x": "over"}}, "run setting.x"),
    "reader-all": (
        "wheel",
        {"setting": {"model_reader": "all"}},
        "run model_reader: ('all', 'all')",
    ),
    "reader-safe": (
        "project",
        {"setting": {"model_reader": "safe-only"}},
        "run model_reader: ('safe-only', 'safe-only')",
    ),
    "package-sbom": ("wheel", {"package_sbom": ["build"]}, "package Sboms"),
    "extra-statement": ("wheel", {"extra": {"kind": "other"}}, "entry keys"),
    "sbom-not-a1": ("project", {"sboms": [["build"], ["build"]]}, "sboms rooted"),
    "sbom-type": ("wheel", {"sboms": [["analyzed"]]}, "sboms rooted"),
    # Seen by the old check too (now as data, facet by facet).
    "outcome-reason": (
        "wheel",
        {"outcome": dataclasses.replace(_outcome(True), reason="file-unreadable")},
        "comment source_outcome: entries differ",
    ),
    "no-container": (
        "wheel",
        {"claim": _moved(_claim(True), "demo/tiny.safetensors", None)},
        "Container None vs None",
    ),
    "other-file": (
        "project",
        {"claim": _moved(_claim(False), "other.safetensors", None)},
        "Source 'other.safetensors' vs 'demo/tiny.safetensors'",
    ),
    "wrong-folder": (
        "wheel",
        {"claim": _moved(_claim(True), "other/tiny.safetensors", _WHEEL)},
        "Source 'tiny.safetensors' vs 'other/tiny.safetensors'",
    ),
    "flat-path": (
        "wheel",
        {"claim": _moved(_claim(True), "tiny.safetensors", _WHEEL)},
        "Source 'tiny.safetensors' vs 'tiny.safetensors'",
    ),
}


@pytest.mark.parametrize(
    ("side", "change", "text"), list(_DIFFERENCES.values()), ids=list(_DIFFERENCES)
)
def test_any_other_difference_fails(
    routes: ModuleType, side: str, change: dict[str, Any], text: str
) -> None:
    project = _graph(False, **(change if side == "project" else {}))
    wheel = _graph(True, **(change if side == "wheel" else {}))
    assert project != _graph(False) or wheel != _graph(True)
    found = _check(routes, project, wheel)
    assert found.startswith("route differences: ") and text in found


def test_an_unreadable_outcome_line_fails(routes: ModuleType) -> None:
    project = _graph(False)
    project[1]["comment"] += "\nSource outcome/1: Outcome: failed"
    assert _check(routes, project, _graph(True)).startswith("comment: unreadable")


@pytest.mark.parametrize("sides", [("project",), ("wheel",), ("project", "wheel")])
def test_a_route_with_no_provenance_on_the_model_fails(
    routes: ModuleType, sides: tuple[str, ...]
) -> None:
    project = _graph(False, bare="project" in sides)
    wheel = _graph(True, bare="wheel" in sides)
    found = _check(routes, project, wheel)
    assert found == f"tiny: no provenance entry on the {sides[0]} route"
