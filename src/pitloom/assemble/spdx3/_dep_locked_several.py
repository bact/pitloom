# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency that its project's lock holds at several versions (one per
marker, or per extra): the lock gives no one version, and the installed one
stands only when it is one of them (ruled 2026-12-30).

See also: :mod:`pitloom.core.locked_conflict` (the lock's own record, of the
main package), :mod:`pitloom.assemble.spdx3._dep_version_record` (the record of
the dependency).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple

from packaging.utils import canonicalize_name

from pitloom.assemble.spdx3.deps_installed import VERSION_FROM_ENVIRONMENT
from pitloom.core.locked_conflict import SeveralVersions
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.extract.lock.common import is_same_version
from pitloom.messages import emit
from pitloom.messages.dependencies import (
    DEPENDENCY_PIN_NOT_LOCKED,
    INSTALLED_NOT_LOCKED_LINE,
)

if TYPE_CHECKING:
    from pitloom.assemble.spdx3._dep_groups import Declared

__all__ = ["NotLocked", "by_name", "without_other_installed"]

log = logging.getLogger(__name__)


class NotLocked(NamedTuple):
    """A string with its *installed* version, and the *locked* ones it is none
    of."""

    installed: Declared
    locked: tuple[str, ...]


def by_name(several: Iterable[SeveralVersions]) -> dict[str, tuple[str, ...]]:
    """The versions of each package of *several*, by its PEP 503 name; of two
    entries of one name, the first's."""
    found: dict[str, tuple[str, ...]] = {}
    for one in several:
        found.setdefault(canonicalize_name(one.package), one.versions)
    return found


def without_other_installed(
    resolved: Sequence[Declared], locked: Mapping[str, tuple[str, ...]]
) -> tuple[Declared, ...]:
    """*resolved*, less each installed version that is none of the several its
    package has in *locked* (PEP 440), with one ``WARNING:`` per package. The
    string keeps what it had (:class:`NotLocked`) for its
    record."""
    kept = []
    said: set[str] = set()
    for one in resolved:
        name = canonicalize_name(one.name)
        versions = locked.get(name, ())
        if (
            one.version_from != VERSION_FROM_ENVIRONMENT
            or not versions
            or any(is_same_version(one.version, version) for version in versions)
        ):
            kept.append(one)
            continue
        if name not in said:
            said.add(name)
            emit(
                log,
                DEPENDENCY_PIN_NOT_LOCKED,
                logging.WARNING,
                line=INSTALLED_NOT_LOCKED_LINE,
                package=one.name,
                locked_versions=frozenset(versions),
                dropped=one.version,
            )
        kept.append(
            replace(
                one,
                version=UNKNOWN_VERSION,
                version_from=None,
                conflict=None,
                not_locked=NotLocked(one, versions),
            )
        )
    return tuple(kept)
