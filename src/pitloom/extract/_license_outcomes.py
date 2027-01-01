# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcome of a licence file that Pitloom did not read: over a
limit, outside its project or package, a Git LFS pointer, unreadable.

One rule for every route (a directory, the Hatchling hook, an sdist, a
wheel, an installed dependency): the reader says why (:class:`Unread`),
beside its stderr line, and :func:`tried_files` makes the records.

See also: :mod:`pitloom.extract._license_root_outcomes` (a file read that
gives no claim), :mod:`pitloom.extract._license_detect` (the reader) and
:class:`pitloom.core.stated_licence.LicenceFilesTried` (what carries them).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.outcome_names import REASON_OUTSIDE_PROJECT
from pitloom.core.path_confine import OutsideRootError
from pitloom.core.run_settings import SETTING_LICENSE_FILE_LIMIT, setting_reason
from pitloom.core.stated_licence import LicenceFilesTried
from pitloom.extract._license_entries import file_origin
from pitloom.extract._license_file_name import holds_the_licence
from pitloom.messages.files import Cap

__all__ = [
    "OUTSIDE",
    "POINTER",
    "LicenceMembers",
    "PastCap",
    "Unread",
    "not_opened",
    "over_cap",
    "tried_files",
]


class Unread(NamedTuple):
    """Why a licence file was not read: the *outcome* of the source, its
    *reason* and the *note*."""

    outcome: cm.Outcome
    reason: str
    note: str | None = None


#: The file is a Git LFS pointer, its content not fetched.
POINTER: Final = Unread(cm.OUTCOME_REFUSED, cm.REASON_LFS_POINTER)
#: The file is outside the project, or outside the package it is listed in.
OUTSIDE: Final = Unread(cm.OUTCOME_REFUSED, REASON_OUTSIDE_PROJECT)


def not_opened(exc: OSError) -> Unread:
    """Why a file that is there was not read, by the error *exc*."""
    if isinstance(exc, OutsideRootError):
        return OUTSIDE
    return Unread(cm.OUTCOME_FAILED, cm.REASON_FILE_UNREADABLE)


def _leaves_open(name: str, why: Unread) -> bool:
    """Whether the file *name*, not read for *why*, leaves the licence of its package
    or model open: it is a licence file, and not one outside, which is no part of it
    and has no effect."""
    return why != OUTSIDE and holds_the_licence(name)


def over_cap(cap: Cap) -> Unread:
    """The refusal of a licence file over *cap*, one of the fixed limits of
    the run record's ``license_file_limit``; ``Note`` names the one."""
    reason = setting_reason(SETTING_LICENSE_FILE_LIMIT)
    return Unread(cm.OUTCOME_REFUSED, reason, cap.note)


class PastCap(NamedTuple):
    """The licence files of one package past the *cap* on their count: their
    *names*, of the *listed* ones."""

    names: tuple[str, ...]
    listed: int
    cap: Cap

    def renamed(self, path_of: Callable[[str], str]) -> PastCap:
        """The same files, each named by *path_of* its name."""
        return PastCap(tuple(map(path_of, self.names)), self.listed, self.cap)


def _outcome(label: str, unread: Unread, container: str | None) -> cm.SourceOutcome:
    """The record of the licence file *label*, in *container* if any."""
    source = file_origin(label, container).ref
    if unread.reason == cm.REASON_LFS_POINTER:
        source = replace(source, kind=cm.KIND_POINTER)
    return cm.SourceOutcome(
        source=source,
        outcome=unread.outcome,
        reason=unread.reason,
        note=unread.note,
    )


def tried_files(
    labels: Iterable[str],
    unread: Mapping[str, Unread],
    container: str | None = None,
    *,
    past: PastCap | None = None,
) -> LicenceFilesTried:
    """The licence files *labels*, in the order read, of a project, of the
    archive named *container* or of a dependency, with the record of each
    *unread* and the refusal of each *past* the cap on their count, which get
    one record between them
    (:func:`~pitloom.extract._license_root_outcomes.licence_outcomes`). One not
    read may leave the licence open (:func:`_leaves_open`)."""
    order = tuple(dict.fromkeys([*labels, *unread]))
    outcomes = tuple(
        _outcome(label, unread[label], container) for label in order if label in unread
    )
    if past is None:
        is_open = any(_leaves_open(name, why) for name, why in unread.items())
        return LicenceFilesTried(order, outcomes, is_open=is_open)
    refused = over_cap(past.cap)
    return LicenceFilesTried(
        order,
        outcomes,
        tuple(_outcome(name, refused, container) for name in past.names),
        past.listed,
        is_open=True,
    )


class LicenceMembers(NamedTuple):
    """The licence sources of a project directory: the *members* read, name to
    bytes, and every file *tried*, with why each one not read was not."""

    members: dict[str, bytes]
    tried: LicenceFilesTried
