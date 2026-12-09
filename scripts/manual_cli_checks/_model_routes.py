# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One model as two routes write it (check 3): found in the project
directory (``embed-wheel --project-dir``) and found inside the wheel
(``wheel --embed``).

Compared as data (``_model_route_records.py``): the ``ai_AIPackage``'s
facts; each provenance entry and source outcome of its comment and of its
statements, facet by facet; any other statement on it; the run record;
the Sboms rooted at it. They must be equal but for :data:`ROUTE_TRAITS`,
the differences the routes really have, each allowed by name. Every other
difference fails the check; one named in :data:`KNOWN_ROUTE_DIFFERENCES`
ends it ``KNOWN`` (``_known.py``) while it is the only kind found.

See also: ``_checks_core.py`` (check 3), ``_harness.py``.
"""

from __future__ import annotations

import dataclasses
from pathlib import PurePosixPath
from typing import Any

from _harness import CheckFailed, ai_packages_by_name, expect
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
    # Finding A1 of the 2026-12-09 review: older behaviour.
    "model-build-sbom": "a project-directory route writes a second "
    "software_Sbom of type build rooted at the model (A1)",
}

#: Differences found on main that are no route trait, waiting for an owner
#: ruling: the check ends KNOWN while only these are found, and fails when
#: one is no longer found (remove it then).
KNOWN_ROUTE_DIFFERENCES: dict[str, str] = {
    "run setting.model_reader": "the run record says model_reader 'all' on "
    "the project route and 'safe-only' on the wheel route (the wheel's model "
    "files are read by the safe readers only, PR 469): whether one model's "
    "two routes should agree is an owner question",
}

#: The Source both entries of a pair get once their own is compared.
_NO_SOURCE = SourceRef(label="")

#: The text a failure of known differences only holds (``_known.py``).
KNOWN_SIGN = "known route differences only"


def _source_differences(
    key: str, here: SourceRef | None, inside: SourceRef | None, wheel_name: str
) -> list[str]:
    """How the wheel route's *inside* differs from the project route's
    *here* beyond :data:`ROUTE_TRAITS`."""
    if here is None or inside is None:
        return [f"{key}: an entry with no Source: {here!r} / {inside!r}"]
    found = []
    # wheel-container
    if inside.container != wheel_name or here.container is not None:
        found.append(f"{key}: Container {here.container!r} vs {inside.container!r}")
    # bare-file-name
    if not (here.label == PurePosixPath(inside.label).name and "/" in inside.label):
        found.append(f"{key}: Source {here.label!r} vs {inside.label!r}")
    if dataclasses.replace(here, label="", container=None) != dataclasses.replace(
        inside, label="", container=None
    ):
        found.append(f"{key}: Kind/Location differ: {here!r} vs {inside!r}")
    return found


def _pair_differences(
    key: str, project: Entry, wheel: Entry, wheel_name: str
) -> list[str]:
    """How one entry of each route for *key* differs beyond the traits."""
    if isinstance(project, Claim) and isinstance(wheel, Claim):
        return _sourced_differences(key, (project, wheel), wheel_name)
    if isinstance(project, SourceOutcome) and isinstance(wheel, SourceOutcome):
        return _sourced_differences(key, (project, wheel), wheel_name)
    return [] if project == wheel else [f"{key}: {project!r} vs {wheel!r}"]


def _sourced_differences(
    key: str,
    pair: tuple[Claim, Claim] | tuple[SourceOutcome, SourceOutcome],
    wheel_name: str,
) -> list[str]:
    """How a claim or outcome of each route differs: its Source beyond the
    traits, then every other key."""
    project, wheel = pair
    found = _source_differences(key, project.source, wheel.source, wheel_name)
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


def model_differences(
    project: list[dict[str, Any]],
    wheel: list[dict[str, Any]],
    name: str,
    wheel_name: str,
) -> list[str]:
    """Every difference beyond :data:`ROUTE_TRAITS` between the records of
    the model *name* in the *project* and *wheel* graphs."""
    one, other = model_records(project, name), model_records(wheel, name)
    found = [f"facts {d}" for d in _data_differences("", one.facts, other.facts)]
    if sorted(one.entries) != sorted(other.entries):
        found.append(f"entry keys: {sorted(one.entries)} vs {sorted(other.entries)}")
    for key in sorted(set(one.entries) & set(other.entries)):
        mine, theirs = one.entries[key], other.entries[key]
        if len(mine) != len(theirs):
            found.append(f"{key}: {len(mine)} entries vs {len(theirs)}")
            continue
        for a, b in zip(mine, theirs, strict=True):
            found += _pair_differences(key, a, b, wheel_name)
    found += [f"run {d}" for d in _data_differences("", one.run, other.run)]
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
    known = sorted(k for k in KNOWN_ROUTE_DIFFERENCES if any(k in d for d in found))
    other = [d for d in found if not any(k in d for k in KNOWN_ROUTE_DIFFERENCES)]
    gone = sorted(set(KNOWN_ROUTE_DIFFERENCES) - set(known))
    expect(not other, "route differences: " + "; ".join(other))
    expect(not gone, f"known route differences no longer found: {gone}; remove them")
    if found:
        raise CheckFailed(f"{KNOWN_SIGN}: " + "; ".join(found))
