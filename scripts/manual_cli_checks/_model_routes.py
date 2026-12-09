# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One model as two routes write it (check 3): found in the project
directory (``embed-wheel --project-dir``) and found inside the wheel
(``wheel --embed``).

Compared as data (``_model_route_records.py``): the ``ai_AIPackage``'s
facts; each provenance entry and source outcome of its comment and of its
statements, facet by facet; any other statement on it; the run record;
the Sboms rooted at it and the document's other Sboms. They must be equal
but for :data:`ROUTE_TRAITS`, the differences the routes really have, each
allowed by name; every other difference fails the check.

See also: ``_checks_core.py`` (check 3), ``_harness.py``.
"""

from __future__ import annotations

import dataclasses
from pathlib import PurePosixPath
from typing import Any, NamedTuple

from _harness import ai_packages_by_name, expect
from _model_route_records import Entry, model_records

from pitloom.core.claim import Claim, SourceOutcome, SourceRef

#: The differences the two routes really have, allowed by name.
ROUTE_TRAITS: dict[str, str] = {
    "wheel-container": "the wheel route's Source has the wheel as Container; "
    "the project route's has none",
    # Open point OP9 of
    # working-docs/design/provenance-taxonomy/wiring-step-3/questions.md.
    "bare-file-name": "the project route names the model file alone, the "
    "wheel route by its path inside the wheel (OP9)",
    # Finding A1 of the 2026-12-09 review (older behaviour, recorded in the
    # combined-review findings): the project-directory routes add a second
    # software_Sbom of type build, and type their own Sbom build too.
    "model-build-sbom": "a project-directory route writes a second "
    "software_Sbom of type build rooted at the model (A1)",
    "build-sbom-type": "the project route's Sbom of the package is of type "
    "build, the wheel route's analyzed (A1)",
    # The reader gate of a wheel (docs/ai-model-scan-limits.md, "Settings
    # that change the SBOM"): without --trust-model-files a wheel's models
    # are read by the safe readers only; a project directory has no gate.
    "wheel-safe-readers": "the run record's model_reader is all on the "
    "project route and safe-only on the wheel route",
}

#: The Source both entries of a pair get once their own is compared.
_NO_SOURCE = SourceRef(label="")
#: The run record's key of the readers that ran, and its value per route.
_READER_KEY = "model_reader"
_READERS = ("all", "safe-only")


class _Wheel(NamedTuple):
    """The wheel route's side: the wheel's file *name*, and the *members*
    the model contains there (the paths its Source may name)."""

    name: str
    members: frozenset[str]


def _source_differences(
    key: str, here: SourceRef | None, inside: SourceRef | None, wheel: _Wheel
) -> list[str]:
    """How the wheel route's *inside* differs from the project route's
    *here* beyond :data:`ROUTE_TRAITS`."""
    if here is None or inside is None:
        return [f"{key}: an entry with no Source: {here!r} / {inside!r}"]
    found = []
    # wheel-container
    if inside.container != wheel.name or here.container is not None:
        found.append(f"{key}: Container {here.container!r} vs {inside.container!r}")
    # bare-file-name: the wheel side names the member the model contains
    # there, the project side that member's base name.
    if not (
        inside.label in wheel.members and here.label == PurePosixPath(inside.label).name
    ):
        found.append(f"{key}: Source {here.label!r} vs {inside.label!r}")
    if dataclasses.replace(here, label="", container=None) != dataclasses.replace(
        inside, label="", container=None
    ):
        found.append(f"{key}: Kind/Location differ: {here!r} vs {inside!r}")
    return found


def _pair_differences(
    key: str, project: Entry, wheel: Entry, side: _Wheel
) -> list[str]:
    """How one entry of each route for *key* differs beyond the traits."""
    if isinstance(project, Claim) and isinstance(wheel, Claim):
        return _sourced_differences(key, (project, wheel), side)
    if isinstance(project, SourceOutcome) and isinstance(wheel, SourceOutcome):
        return _sourced_differences(key, (project, wheel), side)
    return [] if project == wheel else [f"{key}: {project!r} vs {wheel!r}"]


def _sourced_differences(
    key: str,
    pair: tuple[Claim, Claim] | tuple[SourceOutcome, SourceOutcome],
    side: _Wheel,
) -> list[str]:
    """How a claim or outcome of each route differs: its Source beyond the
    traits, then every other key."""
    project, wheel = pair
    found = _source_differences(key, project.source, wheel.source, side)
    if dataclasses.replace(project, source=_NO_SOURCE) != dataclasses.replace(
        wheel, source=_NO_SOURCE
    ):
        found.append(f"{key}: entries differ: {project!r} vs {wheel!r}")
    return found


def _data_differences(where: str, project: Any, wheel: Any) -> list[str]:
    """Each path at which JSON data *project* and *wheel* differ."""
    if isinstance(project, dict) and isinstance(wheel, dict):
        found = []
        for key in sorted(set(project) | set(wheel)):
            path = f"{where}.{key}" if where else key
            found += _data_differences(path, project.get(key), wheel.get(key))
        return found
    return [] if project == wheel else [f"{where}: {project!r} vs {wheel!r}"]


def _run_differences(project: Any, wheel: Any) -> list[str]:
    """How the run records differ beyond the trait wheel-safe-readers."""
    if not (isinstance(project, dict) and isinstance(wheel, dict)):
        return [f"run record: {project!r} vs {wheel!r}"]
    mine, theirs = project.get("setting"), wheel.get("setting")
    if not (isinstance(mine, dict) and isinstance(theirs, dict)):
        return [f"run settings: {mine!r} vs {theirs!r}"]
    readers = (str(mine.get(_READER_KEY)), str(theirs.get(_READER_KEY)))
    found = [] if readers == _READERS else [f"run {_READER_KEY}: {readers}"]
    project, wheel = (
        {**record, "setting": {k: v for k, v in s.items() if k != _READER_KEY}}
        for record, s in ((project, mine), (wheel, theirs))
    )
    return found + [f"run {d}" for d in _data_differences("", project, wheel)]


def _package_sboms(graph: list[dict[str, Any]]) -> list[tuple[str, ...]]:
    """The sbomType of each Sbom rooted at no model, sorted."""
    models = {e.get("spdxId") for e in graph if e.get("type") == "ai_AIPackage"}
    return sorted(
        tuple(e.get("software_sbomType", []))
        for e in graph
        if e.get("type") == "software_Sbom" and not models & set(e["rootElement"])
    )


def model_differences(
    project: list[dict[str, Any]],
    wheel: list[dict[str, Any]],
    name: str,
    wheel_name: str,
) -> list[str]:
    """Every difference beyond :data:`ROUTE_TRAITS` between the records of
    the model *name* in the *project* and *wheel* graphs."""
    one, other = model_records(project, name), model_records(wheel, name)
    expect(bool(one.entries), f"{name}: no provenance entry on the project route")
    expect(bool(other.entries), f"{name}: no provenance entry on the wheel route")
    side = _Wheel(wheel_name, other.files)
    found = [f"facts {d}" for d in _data_differences("", one.facts, other.facts)]
    if sorted(one.entries) != sorted(other.entries):
        found.append(f"entry keys: {sorted(one.entries)} vs {sorted(other.entries)}")
    for key in sorted(set(one.entries) & set(other.entries)):
        mine, theirs = one.entries[key], other.entries[key]
        if len(mine) != len(theirs):
            found.append(f"{key}: {len(mine)} entries vs {len(theirs)}")
            continue
        for a, b in zip(mine, theirs, strict=True):
            found += _pair_differences(key, a, b, side)
    found += _run_differences(one.run, other.run)
    # model-build-sbom
    if one.sboms != sorted([*other.sboms, ("build",)]):
        found.append(f"sboms rooted at the model: {one.sboms} vs {other.sboms}")
    return found


def expect_model_routes_agree(
    project: list[dict[str, Any]], wheel: list[dict[str, Any]], wheel_name: str
) -> None:
    """Fail unless the routes' graphs *project* and *wheel* hold the same
    models (by name) and each model's records agree as the module says;
    *wheel_name* is the wheel's file name."""
    names = sorted(ai_packages_by_name(project)), sorted(ai_packages_by_name(wheel))
    expect(names[0] == names[1], f"models differ: {names[0]} vs {names[1]}")
    expect(bool(names[0]), "no model on either route")
    found = [
        f"{name}: {d}"
        for name in names[0]
        for d in model_differences(project, wheel, name, wheel_name)
    ]
    # build-sbom-type
    sboms = _package_sboms(project), _package_sboms(wheel)
    if sboms[0] != [("build",)] or sboms[1] != [("analyzed",)]:
        found.append(f"package Sboms: {sboms[0]} vs {sboms[1]}")
    expect(not found, "route differences: " + "; ".join(found))
