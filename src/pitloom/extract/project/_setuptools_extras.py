# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A setuptools ``extras_require`` table split as setuptools splits it: an
``extra:marker`` key's marker joined to each requirement, a key with no
extra unconditional.

See also: :mod:`pitloom.extract.project._setuptools_options` (its caller).
"""

from __future__ import annotations

from typing import Any

from packaging.markers import InvalidMarker
from packaging.requirements import InvalidRequirement

from pitloom.core.pep508 import parse_requirement
from pitloom.core.requirements import add_marker, warn_skipped_extra_entry
from pitloom.log_masking import masked_text

__all__ = ["split_extra_table"]


def _shown_failure(exc: InvalidMarker, key: str) -> InvalidMarker:
    """*exc*, the failure to read the marker of the extra *key*, without the
    marker it quotes when *key* holds a credential: the ``:`` that starts the
    marker may be the one of ``user:password@host``."""
    if masked_text(key) == key:
        return exc
    return InvalidMarker(str(exc).partition("\n")[0])


def _extra_requirements(
    key: str, requirements: list[str], quiet: bool
) -> tuple[str, list[str]]:
    """``(extra, requirements)`` for an ``extras_require`` *key*; setuptools'
    ``extra:marker`` key gives each requirement the marker too. A
    requirement or marker that cannot be read is dropped with a
    ``WARNING:``."""
    extra, _, marker = key.partition(":")
    if not marker:  # as setuptools: an empty marker is none, a blank one invalid
        return extra.strip(), requirements
    merged: list[str] = []
    for text in requirements:
        try:
            req = parse_requirement(text, quiet=quiet)
            add_marker(req, marker)
        except InvalidRequirement:
            warn_skipped_extra_entry(
                "extras_require", key, text, "not-pep-508", quiet=quiet
            )
            continue
        except InvalidMarker as exc:
            shown = _shown_failure(exc, key)
            warn_skipped_extra_entry(
                "extras_require", key, text, "marker", failure=shown, quiet=quiet
            )
            continue
        merged.append(str(req))
    return extra.strip(), merged


def split_extra_table(
    table: dict[str, Any] | None, quiet: bool
) -> tuple[list[str], dict[str, list[str]]]:
    """*table*, ``extras_require`` as read (``None``: none), as
    ``(unconditional, extras)``: an ``extra:marker`` key's marker joined to
    each requirement, one with no extra unconditional, as setuptools moves
    it to ``install_requires``."""
    unconditional: list[str] = []
    extras: dict[str, list[str]] = {}
    for key, requirements in (table or {}).items():
        extra, reqs = _extra_requirements(key, requirements, quiet)
        if extra:
            extras.setdefault(extra, []).extend(reqs)
        else:
            unconditional.extend(reqs)
    return unconditional, extras
