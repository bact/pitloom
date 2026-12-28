# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``[project.optional-dependencies]`` added to a settled dependency list.

A ``[project]`` reader builds its metadata with the base
``dependencies`` only, fills gaps from ``[tool.poetry]``
(:func:`~pitloom.core.project.merge_project_metadata`), then calls
:func:`add_optional_dependencies`. The base list and the extras each come
from the table that declares them, as Poetry reads a ``[project]`` with
``dynamic = ["dependencies"]``: extras in the list before the merge would
make it non-empty, and a non-empty list wins the merge whole.

See also: :func:`pitloom.core.requirements.flatten_optional_dependencies`.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping
from typing import NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.entry import entry_claims
from pitloom.core.dependency_statements import requirement_claims
from pitloom.core.field_origin import FieldOrigin, located, stated_claim
from pitloom.core.internal_error import InternalError
from pitloom.core.project import ProjectMetadata
from pitloom.core.requirements import flatten_optional_dependencies

OPTIONAL_DEPENDENCIES_FIELD = "project.optional-dependencies"


class ExtrasClaim(NamedTuple):
    """The claim of the extras, when it says more than that their table
    states them (a ``setup.py`` keyword, ``parsed``), and *moved*, how many
    of the last base requirements that table states too, with no extra
    (setuptools' ``extras_require``)."""

    claim: cm.Claim
    moved: int = 0


def extras_table(
    label: str,
    location: str = OPTIONAL_DEPENDENCIES_FIELD,
    kind: cm.SourceKind = cm.KIND_MANIFEST,
) -> cm.SourceRef:
    """The extras' table *location* of the source *label*, of the kind
    *kind* (``pyproject.toml``, ``project.optional-dependencies``)."""
    return cm.SourceRef(label=label, kind=kind, location=location)


def static_extras(dynamic: object) -> bool:
    """Whether ``[project]``, with *dynamic* as its ``dynamic``, states all
    its extras itself: ``optional-dependencies`` is not listed, so no build
    step adds one."""
    return not (isinstance(dynamic, list) and "optional-dependencies" in dynamic)


# pylint: disable-next=too-many-arguments
def add_optional_dependencies(
    metadata: ProjectMetadata,
    optional: Mapping[str, Iterable[str]] | None,
    *,
    declared: bool,
    own: cm.SourceRef,
    read: ExtrasClaim | None = None,
    base_source: str | None = "dependencies",
    complete: bool = True,
    quiet: bool = False,
) -> None:
    """Append *optional* to *metadata*'s dependencies, tagged as a built
    wheel's ``Requires-Dist`` has them, self-references expanded.

    *own* is the extras' table (:func:`extras_table`). *declared*: it is in
    the raw data, even empty; the ``dependencies`` provenance then names
    its location and its source, next to the source and field the base
    list came from, of *own*'s kind. *read*: their claim, ``None``
    for the plain one, that *own* states them. The
    ``WARNING:`` for an entry that cannot be used names the location
    without its ``project.`` prefix; *quiet* silences it. *base_source*
    names the base list's table in the line for a self-reference to an
    extra *optional* does not declare; ``None`` when that list is checked
    where it is read (``[tool.poetry]``). No such line is said when
    *optional* is not *complete*: an extra could not be read.
    """
    field = cm.location_text(own.location) or OPTIONAL_DEPENDENCIES_FIELD
    moved = read.moved if read else 0
    stated_by_base = len(metadata.dependencies) - moved
    metadata.dependencies = flatten_optional_dependencies(
        metadata.dependencies,
        optional,
        metadata.name,
        source=field.removeprefix("project."),
        base_source=base_source,
        moved=moved,
        complete=complete,
        quiet=quiet,
    )
    if declared:
        _record_origin(
            metadata,
            dataclasses.replace(own, location=field),
            read,
            stated_by_base,
        )


def _record_origin(
    metadata: ProjectMetadata,
    own: cm.SourceRef,
    read: ExtrasClaim | None,
    stated_by_base: int,
) -> None:
    """Record the ``dependencies`` origin of a list with *own*'s extras
    appended after its first *stated_by_base* entries."""
    kind = own.kind or cm.KIND_MANIFEST
    if read is not None:
        mine = read.claim
    else:
        mine = stated_claim("dependencies", dataclasses.replace(own, kind=kind))
    base = _base_claims(metadata)
    claims = _joined(base, mine)
    labels = dict.fromkeys(_source(c).label for c in claims)
    keys = dict.fromkeys(k for c in claims for k in _keys(_source(c)))
    metadata.record_dependencies_origin(
        FieldOrigin(", ".join(labels), ", ".join(keys)), kind, claims=claims
    )
    if len(claims) > 1 and len(base) == 1:
        listed = metadata.dependencies
        metadata.dependency_claims = requirement_claims(
            ((base[0], listed[:stated_by_base]), (mine, listed[stated_by_base:]))
        )


def _source(claim: cm.Claim) -> cm.SourceRef:
    """*claim*'s source.

    Raises:
        pitloom.core.internal_error.InternalError: It has none (every claim
            of an entry has one).
    """
    if claim.source is None:
        raise InternalError("a dependencies claim with no source")
    return claim.source


def _keys(source: cm.SourceRef) -> tuple[str, ...]:
    """The keys *source*'s location names, none for no location."""
    if source.location is None:
        return ()
    if isinstance(source.location, str):
        return (source.location,)
    return source.location


def _same_file(claim: cm.Claim, other: cm.Claim) -> bool:
    """Whether *claim* and *other* are read from one file by one way: the
    same source but its location, the same asserter, class and technique."""
    return dataclasses.replace(_source(claim), location=None) == dataclasses.replace(
        _source(other), location=None
    ) and (claim.asserter, claim.method, claim.technique) == (
        other.asserter,
        other.method,
        other.technique,
    )


def _joined(base: tuple[cm.Claim, ...], mine: cm.Claim) -> tuple[cm.Claim, ...]:
    """*base* with *mine* added: as further keys of the location of a
    claim of the same file (:func:`_same_file`), else as a claim of its
    own after them."""
    for index, claim in enumerate(base):
        if _same_file(claim, mine):
            source = _source(claim)
            keys = located(dict.fromkeys((*_keys(source), *_keys(_source(mine)))))
            joined = dataclasses.replace(
                claim, source=dataclasses.replace(source, location=keys)
            )
            return (*base[:index], joined, *base[index + 1 :])
    return (*base, mine)


def _base_claims(metadata: ProjectMetadata) -> tuple[cm.Claim, ...]:
    """The claims its reader recorded of the base list of *metadata*; none
    when it recorded none. No library caller's entry gets here: a reader
    joins the extras to metadata it has just made.

    Raises:
        pitloom.core.internal_error.InternalError: The entry keeps no claim.
    """
    prior = metadata.provenance.get("dependencies")
    if not prior:
        return ()
    found = entry_claims(prior) if isinstance(prior, cm.ClaimText) else None
    if found is None:
        raise InternalError("a reader's dependencies entry keeps no claim")
    return found
