# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project's dependency that is installed only in a folder named for one
package whose metadata states another
(:mod:`pitloom.extract.installed_misnamed`).

Neither name is chosen (ruled 2026-12-30). A dependency either name fits, that
no pin, lock or copy under its own name gives a version, has the version both
the folder and its metadata give, and nothing else of the folder: its licence,
authors and URLs are of whichever package it is. It has none, and a source
outcome instead, where the two versions differ or one is missing, and where the
folder fits two names the project needs (it can be only one of them), or several
such folders do not agree.

See also: :mod:`pitloom.assemble.spdx3._dep_groups` (the caller),
:mod:`pitloom.assemble.spdx3._dep_version_record` (the ``version`` entry).
"""

from __future__ import annotations

import logging
from collections.abc import Collection, Iterable, Sequence
from dataclasses import replace
from importlib.metadata import PackageNotFoundError
from typing import TYPE_CHECKING, Final, NamedTuple

from packaging.utils import canonicalize_name

from pitloom.assemble.spdx3._dep_version_conflict import installed_conflict
from pitloom.assemble.spdx3.deps_installed import VERSION_FROM_ENVIRONMENT
from pitloom.core import claim as cm
from pitloom.core.claim.outcome_names import REASON_SOURCE_MALFORMED
from pitloom.core.dependency_claims import environment_version_claim
from pitloom.core.installed_packages import (
    installed_distribution,
    installed_path,
    misnamed_folders,
)
from pitloom.core.pep440 import parse_version
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.extract.env_left_out import unread_metadata
from pitloom.extract.installed_misnamed import (
    Misnamed,
    misnamed_at,
    misnamed_in,
    place_of,
)
from pitloom.messages.metadata import METADATA_REFUSED, warn_misnamed_dependency

if TYPE_CHECKING:
    from pitloom.assemble.spdx3._dep_groups import Declared, DependencyGroup

__all__ = ["Fit", "MisnamedFolders", "misnamed_outcomes", "misnamed_version_claim"]

log = logging.getLogger(__name__)

#: Why a folder gives a dependency no version.
_DIFFER: Final = "the two versions differ"
_MISSING: Final = "a version is missing or is not a version"
_NOT_READ: Final = "it is in no directory, so no version of it is read"
_BOTH_NEEDED: Final = "the project needs both"
_NO_AGREEMENT: Final = "other such directories give no version or another"
#: Of a folder passed over for a copy installed under the dependency's own name.
_PASSED_OVER: Final = "passed over"


class Fit(NamedTuple):
    """A folder one of whose names is a dependency's, and why it gives that no
    version (``None``: it gives one)."""

    folder: Misnamed
    problem: str | None


def _is_installed(name: str) -> bool:
    """Whether a copy of *name* is installed under its own name: one that states
    it, or whose metadata the system refuses to open. A folder with none, which
    an uninstall left, is no copy."""
    try:
        installed_distribution(name)
    except PackageNotFoundError:
        return False
    unread = unread_metadata(name)
    return unread is None or unread[1] == METADATA_REFUSED


def _own_problem(folder: Misnamed, needed: Collection[str]) -> str | None:
    """Why *folder* on its own gives no version, *needed* being each name the
    project depends on."""
    if folder.names <= set(needed):
        return _BOTH_NEEDED
    if folder.version is not None:
        return None
    if not folder.is_read:
        return _NOT_READ
    versions = (folder.named_version, folder.stated_version)
    return _MISSING if None in map(parse_version, versions) else _DIFFER


def _judged(folders: Sequence[Misnamed], needed: Collection[str]) -> tuple[Fit, ...]:
    """*folders*, all that fit one dependency: each gives a version only when
    every one gives the same."""
    problems = [_own_problem(one, needed) for one in folders]
    agreed = not any(problems) and len({one.version for one in folders}) == 1
    return tuple(
        Fit(one, problem if problem or agreed else _NO_AGREEMENT)
        for one, problem in zip(folders, problems, strict=True)
    )


class MisnamedFolders:
    """The folders of one document's installed packages, read once, each said
    once. *beside*: the names of its packages that are in another list than the
    one settled (the lock's)."""

    def __init__(self, beside: Iterable[str] = ()) -> None:
        self._beside = frozenset(map(canonicalize_name, beside))
        self._said: set[str] = set()
        self._found: dict[str, Misnamed] | None = None

    def _all(self) -> dict[str, Misnamed]:
        if self._found is None:
            self._found = {
                place_of(one.path): one for one in misnamed_in(installed_path())
            }
        return self._found

    def _fits(self, name: str, needed: Collection[str]) -> tuple[Fit, ...]:
        """The folders the package *name* could be in, by path: with no copy of
        its own, any that one of the two names fits; else those passed over as
        that copy was looked for. *needed*: :func:`_judged`."""
        found = {
            place_of(path): misnamed_at(path, name, stated)
            for path, stated in misnamed_folders(name)
        }
        among = {key: one for key, one in self._all().items() if name in one.names}
        own = bool(found or among) and _is_installed(name)
        if not own:
            found |= among
        folders = sorted(found.values(), key=lambda one: one.path)
        if own:
            return tuple(Fit(one, _PASSED_OVER) for one in folders)
        return _judged(folders, needed)

    def settle(self, resolved: Sequence[Declared]) -> tuple[Declared, ...]:
        """*resolved*, each with the folders it could be in, and one that has no
        version yet with that of the folders, if they give one."""
        names = {canonicalize_name(one.name) for one in resolved}
        fits = {name: self._fits(name, names | self._beside) for name in names}
        settled = []
        for one in resolved:
            found = fits[canonicalize_name(one.name)]
            given = _version_of(found)
            if one.version == UNKNOWN_VERSION and given is not None:
                one = replace(
                    one,
                    version=given,
                    version_from=VERSION_FROM_ENVIRONMENT,
                    conflict=installed_conflict(one.dep, given),
                )
            settled.append(replace(one, folders=found))
        return tuple(settled)

    def say(self, resolved: Iterable[Declared]) -> None:
        """One ``WARNING:`` for each folder of *resolved*, as settled, not said
        yet: whether a dependency takes the version."""
        found: dict[str, tuple[Misnamed, set[str], bool]] = {}
        for one in resolved:
            for folder, _ in one.folders:
                place = place_of(folder.path)
                _, names, taken = found.get(place, (folder, set(), False))
                names.add(canonicalize_name(one.name))
                found[place] = (folder, names, taken or gives_version(one))
        for place, (folder, names, taken) in sorted(found.items()):
            if place in self._said:
                continue
            self._said.add(place)
            warn_misnamed_dependency(
                log,
                folder=folder.path,
                in_folder=folder.in_folder,
                in_metadata=folder.in_metadata,
                packages=sorted(names),
                version_taken=taken,
            )


def _version_of(fits: Sequence[Fit]) -> str | None:
    """The version of *fits*, as a metadata file spells it; of several
    spellings the shortest, then the first in order, whatever their folders."""
    if not fits or fits[0].problem is not None:
        return None
    return min((one.folder.stated_version or "" for one in fits), key=_by_length)


def _by_length(text: str) -> tuple[int, str]:
    return len(text), text


def gives_version(declared: Declared) -> bool:
    """Whether the version of *declared* is its folders': no copy under its own
    name gives one where they do."""
    return (
        declared.version_from == VERSION_FROM_ENVIRONMENT
        and _version_of(declared.folders) is not None
    )


def misnamed_version_claim(declared: Declared, package: str) -> cm.Claim | None:
    """The claim of the version of *package* where *declared* has it from such a
    folder: of the metadata, with the name of the folder, and any other folder,
    as sources that agree. ``None`` where it has not."""
    if not gives_version(declared):
        return None
    folders = [fit.folder for fit in declared.folders]
    agrees = [
        cm.Agreeing(source=one.label, kind=cm.KIND_ENVIRONMENT) for one in folders[1:]
    ] + [cm.Agreeing(source=one.entry, kind=cm.KIND_ARTIFACT_NAME) for one in folders]
    return replace(
        environment_version_claim(package, folders[0].label),
        agrees=tuple(agrees),
        note=_note(folders[0]),
    )


def _note(folder: Misnamed) -> str:
    return (
        f"directory named for {folder.in_folder}, metadata states {folder.in_metadata}"
    )


def misnamed_outcomes(group: DependencyGroup) -> tuple[cm.SourceOutcome, ...]:
    """The outcome of each folder that *group*'s package could be in and has no
    version from, when nothing else gives it one."""
    if group.version != UNKNOWN_VERSION:
        return ()
    return tuple(
        cm.SourceOutcome(
            source=cm.SourceRef(label=folder.label, kind=cm.KIND_ENVIRONMENT),
            outcome=cm.OUTCOME_FAILED,
            reason=REASON_SOURCE_MALFORMED,
            note=f"{_note(folder)}; {problem}",
        )
        for folder, problem in group.declared[0].folders
        if problem not in (None, _PASSED_OVER)
    )
