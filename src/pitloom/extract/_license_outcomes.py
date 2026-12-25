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

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.outcome_names import REASON_OUTSIDE_PROJECT
from pitloom.core.path_confine import OutsideRootError
from pitloom.core.run_settings import SETTING_LICENSE_FILE_LIMIT, setting_reason
from pitloom.core.stated_licence import LicenceFilesTried
from pitloom.extract._license_entries import file_origin
from pitloom.messages.files import Cap

__all__ = [
    "OUTSIDE",
    "POINTER",
    "Unread",
    "not_opened",
    "over_cap",
    "over_files_cap",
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


def over_cap(cap: Cap) -> Unread:
    """The refusal of a licence file over *cap*, one of the fixed limits of
    the run record's ``license_file_limit``; ``Note`` names the one."""
    reason = setting_reason(SETTING_LICENSE_FILE_LIMIT)
    return Unread(cm.OUTCOME_REFUSED, reason, cap.note)


def over_files_cap(
    names: Sequence[str], kept: Sequence[str], cap: Cap
) -> dict[str, Unread]:
    """The one refusal of those of *names* that are not *kept*, past *cap*,
    the count of licence files read of one package: under the first of them,
    with how many they are in its ``Note``, as the one ``WARNING:`` says it.
    Empty when all are kept."""
    left = [name for name in names if name not in kept]
    if not left:
        return {}
    refused = over_cap(cap)
    note = f"{refused.note}; {len(left)} of {len(names)} not read"
    return {left[0]: refused._replace(note=note)}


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
    labels: Iterable[str], unread: Mapping[str, Unread], container: str | None = None
) -> LicenceFilesTried:
    """The licence files *labels*, in the order read, of a project, of the
    archive named *container* or of a dependency, with the record of each
    *unread*."""
    order = tuple(dict.fromkeys([*labels, *unread]))
    outcomes = tuple(
        _outcome(label, unread[label], container) for label in order if label in unread
    )
    return LicenceFilesTried(order, outcomes)
