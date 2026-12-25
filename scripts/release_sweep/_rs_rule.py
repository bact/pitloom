# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One rule of the release sweep's table.

See also: ``_rs_rules.py`` (how a kind finds its rule).
"""

from __future__ import annotations

from typing import NamedTuple

__all__ = ["Rule"]


class Rule(NamedTuple):
    """A change for users, *what*, of the area *area*, made by *pulls*.
    *told*: words of its change log line (white space aside), or empty when
    no line tells it. *lost*: what the SBOM no longer says, or empty;
    *lost_in*: the globs of its kinds that lose it. *instead*:
    where a value of the base that is gone went, if not lost; with *lost*
    too, that of the other kinds. *runs*: the globs of the runs it was read
    in; elsewhere its kinds are told anew. *was*: the globs of what the base
    says; another value is told anew.
    *patterns*: its kinds."""

    area: str
    what: str
    pulls: tuple[int, ...]
    told: str
    patterns: tuple[str, ...]
    lost: str = ""
    lost_in: tuple[str, ...] = ("*",)
    instead: str = ""
    runs: tuple[str, ...] = ("*",)
    was: tuple[str, ...] = ("*",)
