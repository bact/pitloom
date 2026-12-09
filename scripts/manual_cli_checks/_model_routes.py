# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One model's ``ai_AIPackage`` as two routes write it (check 3): found in
the project directory (``embed-wheel --project-dir``) and found inside the
wheel (``wheel --embed``).

The facts must be equal. The provenance must differ only where the routes
read different sources: the wheel route names the model by its path inside
the wheel, with the wheel as ``Container``; the project route names it by
its file name, with no ``Container``. Every other part of each entry (Kind,
Location, Asserter, Method, Technique, Basis, Tool, ...) must be equal.

See also: ``_checks_core.py`` (check 3), ``_harness.py``.
"""

from __future__ import annotations

import dataclasses
from pathlib import PurePosixPath
from typing import Any

from _harness import CheckFailed, expect

from pitloom.assemble.spdx3._provenance_comment import read_provenance_comment_line
from pitloom.core.claim import Claim, ParsedClaim


def split_provenance(
    package: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, list[Claim | str]]]:
    """*package* with the provenance lines taken out of its ``comment``,
    and those lines' entries by line prefix plus field, in order: a claim
    of a ``/2`` line, the text of a legacy one."""
    kept: list[str] = []
    entries: dict[str, list[Claim | str]] = {}
    for line in str(package.get("comment", "")).split("\n"):
        found = read_provenance_comment_line(line)
        if found is None:
            kept.append(line)
            continue
        for part in found.parts:
            field, _, text = part.partition(": ")
            read = found.entry(text)
            if isinstance(read, ParsedClaim):
                expect(not read.problems, f"{field}: unreadable claim {text!r}")
            entry = read.claim if isinstance(read, ParsedClaim) else read
            entries.setdefault(f"{found.prefix}{field}", []).append(entry)
    facts = dict(package)
    facts["comment"] = "\n".join(kept)
    return facts, entries


def _sourceless(claim: Claim) -> Claim:
    """*claim* with its ``Source`` label and ``Container`` blanked."""
    if claim.source is None:
        return claim
    source = dataclasses.replace(claim.source, label="", container=None)
    return dataclasses.replace(claim, source=source)


def _expect_pair(
    key: str, project: Claim | str, wheel: Claim | str, wheel_name: str
) -> None:
    """One entry of each route for *key*: the right sources, else equal."""
    if isinstance(project, str) or isinstance(wheel, str):
        expect(project == wheel, f"{key}: {project!r} != {wheel!r}")
        return
    here, inside = project.source, wheel.source
    if here is None or inside is None:
        raise CheckFailed(f"{key}: an entry with no Source: {project!r} / {wheel!r}")
    expect(
        inside.container == wheel_name,
        f"{key}: wheel route Container {inside.container!r}, want {wheel_name!r}",
    )
    expect(here.container is None, f"{key}: project route has a Container")
    # The project route names the file alone: open question OP9 of
    # working-docs/design/provenance-taxonomy/wiring-step-3/questions.md.
    expect(
        here.label == PurePosixPath(inside.label).name and "/" in inside.label,
        f"{key}: Source {here.label!r} (project) vs {inside.label!r} (wheel)",
    )
    expect(
        _sourceless(project) == _sourceless(wheel),
        f"{key}: entries differ beyond Source/Container: {project!r} vs {wheel!r}",
    )


def _expect_model_agrees(
    project: dict[str, Any], wheel: dict[str, Any], wheel_name: str
) -> None:
    """Fail unless *project* and *wheel*, one model's ``ai_AIPackage`` (ids
    aside) from each route, agree as the module says."""
    project_facts, project_entries = split_provenance(project)
    wheel_facts, wheel_entries = split_provenance(wheel)
    expect(
        project_facts == wheel_facts,
        f"AIPackage differs: {project_facts} vs {wheel_facts}",
    )
    expect(bool(project_entries), "no provenance entry on the model")
    expect(
        sorted(project_entries) == sorted(wheel_entries),
        f"provenance fields differ: {sorted(project_entries)} "
        f"vs {sorted(wheel_entries)}",
    )
    for key, found in sorted(project_entries.items()):
        expect(
            len(found) == len(wheel_entries[key]),
            f"{key}: {len(found)} entries vs {len(wheel_entries[key])}",
        )
        for one, other in zip(found, wheel_entries[key], strict=True):
            _expect_pair(key, one, other, wheel_name)


def expect_model_routes_agree(
    project: dict[str, dict[str, Any]],
    wheel: dict[str, dict[str, Any]],
    wheel_name: str,
) -> None:
    """Fail unless the routes found the same models (by name, as
    ``_harness.ai_packages_by_name`` gives them) and each pair agrees as the
    module says; *wheel_name* is the wheel's file name."""
    expect(
        sorted(project) == sorted(wheel),
        f"models differ: {sorted(project)} vs {sorted(wheel)}",
    )
    for name, model in sorted(project.items()):
        _expect_model_agrees(model, wheel[name], wheel_name)
