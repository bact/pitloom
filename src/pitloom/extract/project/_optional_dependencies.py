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

from collections.abc import Iterable, Mapping

from pitloom.core import claim as cm
from pitloom.core.field_origin import FieldOrigin
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import parse_provenance_value
from pitloom.core.requirements import flatten_optional_dependencies

OPTIONAL_DEPENDENCIES_FIELD = "project.optional-dependencies"


def extras_table(
    label: str,
    location: str = OPTIONAL_DEPENDENCIES_FIELD,
    kind: cm.SourceKind = cm.KIND_MANIFEST,
) -> cm.SourceRef:
    """The extras' table *location* of the source *label*, of the kind
    *kind* (``pyproject.toml``, ``project.optional-dependencies``)."""
    return cm.SourceRef(label=label, kind=kind, location=location)


def add_optional_dependencies(
    metadata: ProjectMetadata,
    optional: Mapping[str, Iterable[str]] | None,
    *,
    declared: bool,
    own: cm.SourceRef,
    quiet: bool = False,
) -> None:
    """Append *optional* to *metadata*'s dependencies, tagged as a built
    wheel's ``Requires-Dist`` has them, self-references expanded.

    *own* is the extras' table (:func:`extras_table`). *declared*: it is in
    the raw data, even empty; the ``dependencies`` provenance then names
    its location and its source, next to the source and field the base
    list came from, of *own*'s kind. The ``WARNING:`` for an entry that
    cannot be used names the location without its ``project.`` prefix;
    *quiet* silences it.
    """
    field = cm.location_text(own.location) or OPTIONAL_DEPENDENCIES_FIELD
    metadata.dependencies = flatten_optional_dependencies(
        metadata.dependencies,
        optional,
        metadata.name,
        source=field.removeprefix("project."),
        quiet=quiet,
    )
    if declared:
        base = _base_origin(metadata)
        sources = dict.fromkeys(s for s in (base[0], own.label) if s)
        fields = dict.fromkeys(f for f in (base[1], field) if f)
        metadata.record_dependencies_origin(
            FieldOrigin(", ".join(sources), ", ".join(fields)),
            own.kind or cm.KIND_MANIFEST,
        )


def _base_origin(metadata: ProjectMetadata) -> tuple[str | None, str | None]:
    """``(source, field)`` the base list of *metadata* came from: the
    origin its reader recorded, else (a provenance string set without one)
    what that string names; ``None`` for what it does not name."""
    origin = metadata.stated_dependencies_origin()
    if origin is not None:
        return origin.file, origin.field
    prior = metadata.provenance.get("dependencies")
    entry = parse_provenance_value(prior) if prior else {}
    return entry.get("source"), entry.get("location")
