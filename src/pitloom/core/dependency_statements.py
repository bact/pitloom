# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which file states each requirement of a project whose dependency list
is read from two files (``setup.py``'s ``install_requires`` and
``setup.cfg``'s ``extras_require``; ``pyproject.toml`` beside either, for
a list that is dynamic in part). The entry of such a list has a claim
per file and names no requirement, so a reader records the claims of each
one before it joins the lists (:func:`requirement_claims`).

A requirement is looked up by its canonical spelling
(:func:`~pitloom.core.requirements.normalize_dependency_specifier`), as
the SBOM shows it, whichever spelling the file has.

See also: :attr:`pitloom.core.project.ProjectMetadata.dependency_claims`
(where a reader keeps them) and
:mod:`pitloom.assemble.spdx3._dep_version_record` (a version's claim).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.requirements import normalize_dependency_specifier

__all__ = ["claims_of_requirement", "requirement_claims"]


def _spelling(requirement: str) -> str:
    """The key of *requirement*: one spelling for every way to write it."""
    return normalize_dependency_specifier(requirement, quiet=True)


def requirement_claims(
    parts: Iterable[tuple[cm.Claim, Iterable[str]]],
) -> dict[str, tuple[cm.Claim, ...]]:
    """The claims of each requirement of *parts*, the claim of each list
    joined and its requirements: two for one that both lists hold, in the
    order of *parts*, a repeated claim once."""
    found: dict[str, tuple[cm.Claim, ...]] = {}
    for claim, requirements in parts:
        for key in map(_spelling, requirements):
            held = found.get(key, ())
            if claim not in held:
                found[key] = (*held, claim)
    return found


def claims_of_requirement(
    claims: Mapping[str, tuple[cm.Claim, ...]], requirement: str, listing: str
) -> tuple[cm.Claim, ...]:
    """The claims in *claims* (:func:`requirement_claims`) of *requirement*,
    of the list whose entry is *listing*; none when *listing* names not
    every file they are of (a library caller set it since)."""
    held = claims.get(_spelling(requirement), ())
    if not held or not isinstance(listing, ClaimEntry):
        return ()
    files = {_file(claim) for claim in listing.claims}
    return held if files.issuperset(map(_file, held)) else ()


def _file(claim: cm.Claim) -> tuple[str, str | None] | None:
    source = claim.source
    return None if source is None else (source.label, source.kind)
