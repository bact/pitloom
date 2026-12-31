# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What each source of one element says of its licence, as written.

A reader records every licence it finds, also one that loses to another
in its cascade, as a :class:`StatedLicence`: the text and its source, not
interpreted. A merge of two metadata joins both sides' lists
(:func:`joined_licences`), whichever licence it keeps.

See also: :mod:`pitloom.extract._license_reading` (which reads them, when
asked) and :attr:`pitloom.core.project.ProjectMetadata.stated_licences`.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import NamedTuple

from pitloom.core.claim import SourceOutcome, SourceRef
from pitloom.core.lfs_pointer import is_pointer_text

__all__ = [
    "LicenceFilesRead",
    "LicenceFilesTried",
    "StatedLicence",
    "joined_licences",
    "joined_tried",
    "stated_licences",
]


class StatedLicence(NamedTuple):
    """One source's licence: *text*, as written (an id, an expression, a
    name, a licence text; the ``License ::`` classifiers of one source are
    one statement, a tuple of them); *source*, where it is; *is_file*,
    whether the text is a whole licence file, not a value. For a dependency:
    *package*, its name."""

    text: str | tuple[str, ...]
    source: SourceRef
    is_file: bool = False
    package: str | None = None


class LicenceFilesTried(NamedTuple):
    """The licence files a reader went to: the *labels* of all, in the order
    read; the *outcomes* of those that gave nothing to read; the refusal
    of each *past* the cap on their count, of the *listed* ones it counts; and
    whether the licence *is_open*, one of those not read being the package's own
    (:func:`~pitloom.extract._license_outcomes.tried_files`)."""

    labels: tuple[str, ...] = ()
    outcomes: tuple[SourceOutcome, ...] = ()
    past: tuple[SourceOutcome, ...] = ()
    listed: int = 0
    is_open: bool = False


class LicenceFilesRead(NamedTuple):
    """The licence files of a model's folder: what each one read *stated*, and
    every one *tried*; the *rule* that chose the revision they are of, if one
    did (a Hub repository's ``default-branch``)."""

    stated: tuple[StatedLicence, ...] = ()
    tried: LicenceFilesTried = LicenceFilesTried()
    rule: str | None = None


def joined_tried(*groups: LicenceFilesTried | None) -> LicenceFilesTried | None:
    """The files of *groups*, the first group first, each once; ``None``
    when every group is."""
    found = [group for group in groups if group is not None]
    if not found:
        return None
    labels = dict.fromkeys(label for group in found for label in group.labels)
    outcomes = dict.fromkeys(one for group in found for one in group.outcomes)
    past = dict.fromkeys(one for group in found for one in group.past)
    listed = max(group.listed for group in found)
    return LicenceFilesTried(
        tuple(labels),
        tuple(outcomes),
        tuple(past),
        listed,
        any(group.is_open for group in found),
    )


def _states(text: str | tuple[str, ...] | None) -> bool:
    if not isinstance(text, str):
        return bool(text)
    return bool(text.strip()) and not is_pointer_text(text)


def stated_licences(
    *stated: tuple[str | tuple[str, ...] | None, SourceRef],
) -> tuple[StatedLicence, ...]:
    """Each value of *stated* with its source, in the order given; not one
    that is absent, empty, blank or a whole Git LFS pointer (a licence file not
    pulled, written in as its text), which states no licence."""
    return tuple(
        StatedLicence(text, source)
        for text, source in stated
        if text is not None and _states(text)
    )


def joined_licences(*groups: Iterable[StatedLicence]) -> tuple[StatedLicence, ...]:
    """The licences of *groups*, the first group first, each once."""
    return tuple(dict.fromkeys(licence for group in groups for licence in group))
