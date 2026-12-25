# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance key of each field of the project metadata.

See also: :mod:`pitloom.core.project` (the fields, and the merge that asks
whether a source declared one).
"""

from __future__ import annotations

__all__ = ["provenance_key_for"]

#: Maps a :class:`~pitloom.core.project.ProjectMetadata` field name to the
#: literal provenance key its extractors record it under, where they differ:
#:
#: - ``license_name``: every producer (``project.pyproject``,
#:   ``project._setuptools_options``) writes ``provenance["license"]``.
#: - ``locked_dependency_hashes``: companion to ``locked_dependencies``,
#:   sharing its ``provenance["locked_dependencies"]`` record so hashes stay
#:   bound to the winning lock-derived dependency set and never drift.
#: - ``locked_dependencies_origin``: the same record as typed facts.
#: - ``dependencies_origin``, ``dependencies_kind``, ``dependencies_claims``,
#:   ``dependency_claims``: ``provenance["dependencies"]`` as typed facts.
#:
#: Consulted by :func:`~pitloom.core.project.merge_project_metadata`'s
#: "explicitly declared" check, so it looks up the key extractors use
#: instead of a field name that is never present in *provenance*.
_PROVENANCE_KEY_ALIASES: dict[str, str] = {
    "license_name": "license",
    "locked_dependency_hashes": "locked_dependencies",
    "locked_dependencies_origin": "locked_dependencies",
    "dependencies_origin": "dependencies",
    "dependencies_kind": "dependencies",
    "dependencies_claims": "dependencies",
    "dependency_claims": "dependencies",
}


def provenance_key_for(field_name: str) -> str:
    """The literal ``provenance`` dict key *field_name* is actually
    recorded under (:data:`_PROVENANCE_KEY_ALIASES`): the one lookup of
    every "explicitly declared" check."""
    return _PROVENANCE_KEY_ALIASES.get(field_name, field_name)
