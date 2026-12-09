# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a wheel scan names the wheel in its models' claims and source
outcomes (the ``Container``), and what it says of that name.

See also: :mod:`pitloom.extract.scanner_wheel` (the caller) and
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
from pitloom.messages import cut_name, emit
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.wheels import WHEEL_NAME_CONFLICT

__all__ = ["WheelContainer", "say_container", "wheel_container"]

log = logging.getLogger(__name__)

#: :data:`~pitloom.core.wheel_canonical_name.MAX_WHEEL_NAME_CHARS` as its
#: warning names it: the canonical name is the input.
_NAME_CAP = Cap(MAX_WHEEL_NAME_CHARS, "character", "wheel-name", subject="WHEEL")


class WheelContainer(NamedTuple):
    """The wheel's name in a source outcome (:func:`wheel_container`)."""

    name: str
    #: The canonical name, when it is over :data:`_NAME_CAP`.
    over_cap: str | None = None

    @property
    def note(self) -> str | None:
        """The ``Note`` of a source outcome: the cap, when reached."""
        if self.over_cap is None:
            return None
        return f"wheel name, limit {_NAME_CAP.limit} {_NAME_CAP.unit}s"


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
    return WheelContainer(canonical)


def say_container(
    models: list[AiModelMetadata], given: str, container: WheelContainer
) -> None:
    """What the wheel's name in its models' records needs said, once and
    only when a model of the wheel has a record that names it: a source
    outcome or a provenance entry (:func:`_say_name`)."""
    for model in models:
        if model.source_outcome or model.resolve_name()[1]:
            _say_name(given, container)
            return


def _say_name(given: str, container: WheelContainer) -> None:
    """One ``WARNING:`` for a canonical name over :data:`_NAME_CAP`, named
    cut (:func:`~pitloom.messages.cut_name`: a long version or many tags
    could make one line as long as the ``WHEEL`` file); else
    one ``INFO:`` when the wheel's file name *given* names another wheel
    than the name its metadata gives, as the ecosystem compares them
    (:func:`~pitloom.core.wheel_canonical_name.same_wheel_name`: tags in
    another order are the same name); none for the kind word (the wheel's
    reader says why)."""
    if container.over_cap is not None:
        outcome = f"a model's records name it {WHEEL_KIND}"
        warn_over_cap(log, _NAME_CAP, cut_name(container.over_cap), outcome)
    elif container.name != WHEEL_KIND and not same_wheel_name(given, container.name):
        emit(log, WHEEL_NAME_CONFLICT, logging.INFO, archive=given, name=container.name)
