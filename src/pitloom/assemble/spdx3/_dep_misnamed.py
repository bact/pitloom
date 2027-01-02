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
such folders do not agree. What it gives is an installed version as any other
(:mod:`~pitloom.assemble.spdx3._dep_installed_version`).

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
from pitloom.assemble.spdx3._deps_pin_checks import is_placeholder_pin
from pitloom.assemble.spdx3.deps_installed import (
    VERSION_FROM_ENVIRONMENT,
    VERSION_FROM_PIN,
)
from pitloom.core import claim as cm
from pitloom.core.claim.outcome_names import REASON_SOURCE_MALFORMED
from pitloom.core.core_metadata_text import distribution_name
from pitloom.core.dependency_claims import environment_version_claim
from pitloom.core.installed_folders import listed_once
from pitloom.core.installed_packages import (
    installed_distribution,
    installed_path,
    misnamed_folders,
)
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.extract.env_left_out import unread_metadata
from pitloom.extract.installed_misnamed import (
    Misnamed,
    misnamed_at,
    misnamed_in,
    place_of,
)
from pitloom.messages import cut_name
from pitloom.messages.metadata import METADATA_REFUSED, warn_misnamed_dependency

if TYPE_CHECKING:
    from pitloom.assemble.spdx3._dep_groups import Declared, DependencyGroup

__all__ = ["Fit", "MisnamedFolders", "misnamed_outcomes", "misnamed_version_claim"]

log = logging.getLogger(__name__)

#: Why a folder gives a dependency no version.
_DIFFER: Final = "the two versions differ"
_MISSING: Final = "a version is missing or is not a version"
_OVER_CAP: Final = "the version in its metadata is not read"
_NOT_READ: Final = "it is in no directory, so no version of it is read"
_BOTH_NAMED: Final = "the project names both"
_PINNED: Final = "the project pins it"
_PLACEHOLDER: Final = "the project pins it at a placeholder"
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
        dist = installed_distribution(name)
    except PackageNotFoundError:
        return False
    if distribution_name(dist) is not None:
        return True
    unread = unread_metadata(name)
    return unread is None or unread[1] == METADATA_REFUSED


def _own_problem(folder: Misnamed, given: Collection[str]) -> str | None:
    """Why *folder* on its own gives no version, *given* being each name the
    project gives a package: it can be of one of them only."""
    if folder.names <= set(given):
        return _BOTH_NAMED
    if folder.version is not None:
        return None
    if not folder.is_read:
        return _NOT_READ
    if folder.unread and folder.stated_version is None:
        return _OVER_CAP
    return _MISSING if None in folder.releases else _DIFFER


def _judged(folders: Sequence[Misnamed], given: Collection[str]) -> tuple[Fit, ...]:
    """*folders*, all that fit one dependency: each gives a version only when
    every one gives the same."""
    problems = [_own_problem(one, given) for one in folders]
    agreed = not any(problems) and len({one.version for one in folders}) == 1
    return tuple(
        Fit(one, problem if problem or agreed else _NO_AGREEMENT)
        for one, problem in zip(folders, problems, strict=True)
    )


class MisnamedFolders:
    """The folders of one document's installed packages, read once, each said
    once. *beside*: the names the project gives packages that are not in the list
    settled: its own, and those of its other lists."""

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

    def _fits(self, name: str, given: Collection[str]) -> tuple[Fit, ...]:
        """The folders the package *name* could be in, by path: with no copy of
        its own, any that one of the two names fits; else those passed over as
        that copy was looked for. *given*: :func:`_own_problem`."""
        every, found = self._all(), {}
        for path, stated in misnamed_folders(name):
            place = place_of(path)
            one = every.get(place) or misnamed_at(path, name, stated)
            if one is not None:
                found[place] = one
        among = {key: one for key, one in every.items() if name in one.names}
        own = bool(found or among) and _is_installed(name)
        if not own:
            found |= among
        folders = sorted(found.values(), key=lambda one: one.path)
        if own:
            return tuple(Fit(one, _PASSED_OVER) for one in folders)
        return _judged(folders, given)

    def settle(self, resolved: Sequence[Declared]) -> tuple[Declared, ...]:
        """*resolved*, each with the folders it could be in, and one of a package
        that no string of it pins and nothing gives a version, with that of the
        folders, if they give one."""
        with listed_once():
            return self._settled(resolved)

    def _settled(self, resolved: Sequence[Declared]) -> tuple[Declared, ...]:
        names = {canonicalize_name(one.name) for one in resolved}
        given_names = names | self._beside
        fits = {name: self._fits(name, given_names) for name in names}
        pinned = {
            canonicalize_name(one.name)
            for one in resolved
            if one.version_from == VERSION_FROM_PIN
            and not is_placeholder_pin(one.version)
        }
        settled = []
        for one in resolved:
            name = canonicalize_name(one.name)
            found = fits[name]
            chosen = None if name in pinned else _chosen(found)
            given = None if chosen is None else chosen.stated_version
            if one.version_from is None and given is not None:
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


def _chosen(fits: Sequence[Fit]) -> Misnamed | None:
    """The folder of *fits* whose version a dependency has, as its metadata
    spells it; ``None`` when they give none. They agree on the release: the first
    by spelling, then by path."""
    if not fits or fits[0].problem is not None:
        return None
    return min((one.folder for one in fits), key=lambda one: one.stated_version or "")


def gives_version(declared: Declared) -> bool:
    """Whether the version of *declared* is its folders': no copy under its own
    name gives one where they do."""
    return (
        declared.version_from == VERSION_FROM_ENVIRONMENT
        and _chosen(declared.folders) is not None
    )


def misnamed_version_claim(declared: Declared, package: str) -> cm.Claim | None:
    """The claim of the version of *package* where *declared* has it from such a
    folder: of the metadata, with the name of the folder, and any other folder,
    as sources that agree. ``None`` where it has not."""
    chosen = _chosen(declared.folders) if gives_version(declared) else None
    if chosen is None:
        return None
    folders = [fit.folder for fit in declared.folders]
    # Two directories of the search path can each hold one of the same name.
    others = dict.fromkeys(one.label for one in folders if one.label != chosen.label)
    entries = dict.fromkeys(one.entry for one in folders)
    return replace(
        environment_version_claim(package, chosen.label),
        agrees=(
            *(cm.Agreeing(source=one, kind=cm.KIND_ENVIRONMENT) for one in others),
            *(cm.Agreeing(source=one, kind=cm.KIND_ARTIFACT_NAME) for one in entries),
        ),
        note=_note(chosen),
    )


def _note(folder: Misnamed) -> str:
    """The two, each cut and masked as in the message."""
    named, stated = cut_name(folder.in_folder), cut_name(folder.in_metadata)
    return f"directory named for {named}, metadata states {stated}"


def misnamed_outcomes(group: DependencyGroup) -> tuple[cm.SourceOutcome, ...]:
    """The outcome of each folder that *group*'s package could be in and has no
    version from, when nothing else gives it one. A folder that gives one is not
    asked where a string of the package pins it, though for elsewhere; one whose
    version the lock does not hold is in the conflict record."""
    if group.version != UNKNOWN_VERSION:
        return ()
    is_placeholder = group.declared[0].version_from == VERSION_FROM_PIN
    unasked = _PLACEHOLDER if is_placeholder else _PINNED
    outcomes = [
        cm.SourceOutcome(
            source=cm.SourceRef(label=folder.label, kind=cm.KIND_ENVIRONMENT),
            outcome=cm.OUTCOME_FAILED,
            reason=REASON_SOURCE_MALFORMED,
            note=f"{_note(folder)}; {problem or unasked}",
        )
        for folder, problem in group.declared[0].folders
        if problem != _PASSED_OVER and (problem is not None or group.not_locked is None)
    ]
    return tuple(dict.fromkeys(outcomes))
