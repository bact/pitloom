# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The version of a dependency that its declared string and the project's lock
state differently (:class:`VersionConflict`).

The version that stands is the one ``_resolve_version`` keeps: an exact
pin over the lock's version, the lock's version over a range it does not
meet.

See also: :mod:`pitloom.assemble.spdx3.deps_installed` (``_resolve_version``,
whose choice this records),
:mod:`pitloom.assemble.spdx3._dep_version_record` (the conflict record).
"""

from __future__ import annotations

from typing import NamedTuple

from packaging.utils import canonicalize_name

from pitloom.assemble.spdx3._dep_declared_pin import _declared_pin
from pitloom.assemble.spdx3._dep_name import dependency_name
from pitloom.assemble.spdx3._deps_pin_checks import (
    is_exact_pin_conflict,
    is_real_version,
    satisfies_constraint,
)
from pitloom.assemble.spdx3.deps_installed import (
    VersionFrom,
    _resolve_version,
)
from pitloom.core.internal_error import InternalError

__all__ = [
    "VersionConflict",
    "build_dependency_version_conflict",
    "resolve_dependency_with_conflict",
]


class VersionConflict(NamedTuple):
    """One declared string against the lock's version, *locked*: its range
    (*constraint*, ``>=4``) gave way to that version, or, with no
    *constraint*, that version gave way to its exact pin."""

    locked: str
    constraint: str | None = None


def build_dependency_version_conflict(
    dep: str, locked_version: str
) -> VersionConflict | None:
    """The conflict of *dep*'s version with *locked_version*, or ``None``
    when they agree (PEP 440: ``==1.0`` against ``1.0.0`` agrees) or the
    disagreement cannot be determined.

    An exact pin stands over the lock's version; the lock's version over a
    range it does not meet. A placeholder pin
    (``===UNKNOWN``) is no candidate: every placeholder clause is dropped,
    wherever it stands, and the rest is compared (``_declared_pin``; ruled
    2026-12-22). Nor is an exact pin whose environment marker is false here
    (ruled 2026-12-23).

    Re-derives the disagreement apart from ``_resolve_version``'s own
    choice (it parses *dep* again) rather than widening that function's
    two-value return, which many callers unpack.

    ``None`` also when the declared constraint could not be parsed: an
    inability to verify is not a conflict.
    """
    declared_pin = _declared_pin(dep, locked_version)
    req, pinned = declared_pin.req, declared_pin.pinned
    if pinned is not None:
        if is_exact_pin_conflict(req, pinned, locked_version):
            return VersionConflict(locked_version)
        return None
    # ``None``: the declared constraint does not parse, so no disagreement
    # can be confirmed. Never ``False`` without a requirement.
    if req is None or satisfies_constraint(req, locked_version) is not False:
        return None
    return VersionConflict(locked_version, str(req.specifier))


def resolve_dependency_with_conflict(
    dep: str,
    locked_versions: dict[str, str] | None,
    *,
    said: set[str] | None = None,
) -> tuple[str, str, str, VersionFrom | None, VersionConflict | None]:
    """*dep*'s name, the version that stands, where it came from, and its
    conflict with the lock's version when they disagree
    (:func:`build_dependency_version_conflict`). *said*: the memo of the
    placeholder pins said, as ``_resolve_version`` of
    :mod:`pitloom.assemble.spdx3.deps_installed` keeps it.

    Raises:
        pitloom.core.internal_error.InternalError: *dep* names no package
            (:func:`~pitloom.assemble.spdx3._dep_name.named_dependencies`
            leaves such text out first).
    """
    dep_name = dependency_name(dep)
    if dep_name is None:
        raise InternalError("a dependency with no name reached its version")
    locked_ver = (
        locked_versions.get(canonicalize_name(dep_name))
        if locked_versions is not None
        else None
    )
    if not is_real_version(locked_ver):
        # A placeholder locked value (a hand-built list; the lock readers
        # drop one) is no locked version.
        locked_ver = None
    dep_version, version_from = _resolve_version(
        dep_name, dep, locked_version=locked_ver, said=said
    )
    conflict = (
        build_dependency_version_conflict(dep, locked_ver)
        if locked_ver is not None
        else None
    )
    return dep, dep_name, dep_version, version_from, conflict
