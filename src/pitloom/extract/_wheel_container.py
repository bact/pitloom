# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a wheel is named as the ``Container`` of what is read from it (its
models' source outcomes, its metadata claims and licence entries), and
what is said of that name, once per wheel and process whichever reader
says it first.

See also: :mod:`pitloom.extract.scanner_wheel` and
:mod:`pitloom.extract.wheel` (the callers),
:mod:`pitloom.extract._sdist_container` (an sdist's counterpart) and
:mod:`pitloom.core.wheel_canonical_name` (the name).
"""

from __future__ import annotations

import logging
import zipfile
from typing import NamedTuple

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.wheel_canonical_name import (
    MAX_WHEEL_NAME_CHARS,
    WHEEL_KIND,
    same_wheel_name,
    wheel_canonical_name,
)
from pitloom.core.wheel_dist_info import resolve_own_dist_info
from pitloom.messages import cut_name, emit
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.wheels import DIST_INFO_OTHER, WHEEL_NAME_CONFLICT

__all__ = ["WheelContainer", "say_container", "say_name", "wheel_container"]

log = logging.getLogger(__name__)

#: :data:`~pitloom.core.wheel_canonical_name.MAX_WHEEL_NAME_CHARS` as its
#: warning names it: the canonical name is the input.
_NAME_CAP = Cap(MAX_WHEEL_NAME_CHARS, "character", "wheel-name", subject="WHEEL")


class WheelContainer(NamedTuple):
    """The wheel's name in a source outcome (:func:`wheel_container`)."""

    name: str
    #: The canonical name, when it is over :data:`_NAME_CAP`.
    over_cap: str | None = None
    #: Whether the file name given names no ``.dist-info`` of the wheel and
    #: another is read: said as ``dist-info-conflict``, so not again as
    #: ``wheel-name-conflict``.
    other_dist_info: bool = False

    @property
    def note(self) -> str | None:
        """The ``Note`` of a source outcome: the cap, when reached."""
        if self.over_cap is None:
            return None
        return _NAME_CAP.note


def wheel_container(
    zf: zipfile.ZipFile,
    members: list[tuple[str, zipfile.ZipInfo]],
    archive: str,
) -> WheelContainer:
    """The wheel's name in a source outcome: the file name its own metadata
    gives (:func:`~pitloom.core.wheel_canonical_name.wheel_canonical_name`),
    else :data:`~pitloom.core.wheel_canonical_name.WHEEL_KIND`, also for a
    name longer than :data:`_NAME_CAP` (kept as ``over_cap``)."""
    canonical = wheel_canonical_name(zf, members, archive)
    if canonical is None:
        return WheelContainer(WHEEL_KIND)
    if len(canonical) > _NAME_CAP.limit:
        return WheelContainer(WHEEL_KIND, canonical)
    choice = resolve_own_dist_info(archive, [name for name, _ in members])
    return WheelContainer(canonical, other_dist_info=choice.problem == DIST_INFO_OTHER)


def say_container(
    models: list[AiModelMetadata], given: str, container: WheelContainer
) -> None:
    """What the wheel's name in its source outcomes needs said, once and
    only when a model of the wheel has one (:func:`say_name`)."""
    for model in models:
        if model.source_outcome:
            say_name(given, container, "the source outcome names it")
            return


def say_name(given: str, container: WheelContainer, named: str) -> None:
    """One ``WARNING:`` for a canonical name over :data:`_NAME_CAP`, named
    cut (:func:`~pitloom.messages.cut_name`: a long version or many tags
    could make one line as long as the ``WHEEL`` file); else
    one ``INFO:`` when the wheel's file name *given* names another wheel
    than the name its metadata gives, as the ecosystem compares them
    (:func:`~pitloom.core.wheel_canonical_name.same_wheel_name`: tags in
    another order are the same name); none for the kind word (the wheel's
    reader says why), nor where ``dist-info-conflict`` says it. *named*: what
    names the wheel (``the source outcome names it``), before the kind word.
    Each once per wheel and process."""
    if container.over_cap is not None:
        cut = cut_name(container.over_cap)
        outcome = f"{named} {WHEEL_KIND}"
        warn_over_cap(log, _NAME_CAP, cut, outcome, once=True, key=given)
    elif not (
        container.name == WHEEL_KIND
        or container.other_dist_info
        or same_wheel_name(given, container.name)
    ):
        emit(
            log,
            WHEEL_NAME_CONFLICT,
            logging.INFO,
            once=f"{given}:{container.name}",
            archive=given,
            name=container.name,
        )
