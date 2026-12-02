# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``[tool.pitloom]`` keys a surface cannot act on.

See also: :mod:`pitloom.core.inert_options` (the table of inert options and
its settling; it re-exports the names here).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pitloom.core.config import PitloomConfig

__all__ = ["configured_options", "overridden_by_flags"]


def configured_options(config: PitloomConfig) -> dict[str, object]:
    """The options *config* (``[tool.pitloom]``) sets to ``true`` that a
    surface cannot act on, for
    :func:`~pitloom.core.inert_options.settle_inert` with ``configured``.
    Only a value the surface contradicts counts: ``false`` agrees with what
    it does, and an unset key (or the ``update-id-registry`` default) was
    never a choice."""
    explicit: dict[str, object] = {
        "describe_relationship": config.describe_relationship,
        "update_id_registry": (
            config.update_id_registry
            if "update-id-registry" in config.table_keys
            else None
        ),
    }
    return {name: True for name, value in explicit.items() if value is True}


def overridden_by_flags(config: PitloomConfig, names: Iterable[str]) -> PitloomConfig:
    """*config* without the :func:`configured_options` keys in *names*: a
    command-line flag that wins over the file, and that the caller already
    warned about, so the file's key is not noted again."""
    flagged = set(names)
    return dataclasses.replace(
        config,
        describe_relationship=(
            None if "describe_relationship" in flagged else config.describe_relationship
        ),
        table_keys=(
            config.table_keys - {"update-id-registry"}
            if "update_id_registry" in flagged
            else config.table_keys
        ),
    )
