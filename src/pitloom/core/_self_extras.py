# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A requirement on the project itself naming extras it does not declare:
one ``WARNING:`` per entry, naming them.

See also: :func:`pitloom.core.requirements.flatten_optional_dependencies`,
the caller.
"""

from __future__ import annotations

import copy
import logging
from collections.abc import Iterable, Mapping

from hatchling.metadata.utils import normalize_requirement
from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

from pitloom.core.pep508 import parse_requirement
from pitloom.messages.dependencies import warn_undeclared_self_extras

__all__ = ["warn_base_self_extras", "warn_self_extras"]

log = logging.getLogger(__name__)


def warn_self_extras(
    by_extra: dict[str, list[Requirement]], own: str, source: str, quiet: bool
) -> None:
    """Warn of the extras a requirement on the project *own* names but
    *by_extra* does not declare: one line per entry of the extra listing
    it, an entry repeated in any spelling once."""
    for extra in sorted(by_extra):
        for entry, req in _distinct(by_extra[extra]):
            if missing := _undeclared_of(req, own, by_extra):
                warn_undeclared_self_extras(
                    log,
                    missing,
                    dependency=entry,
                    declared_in=source,
                    extra=extra,
                    quiet=quiet,
                )


def warn_base_self_extras(
    base: Iterable[str],
    by_extra: Mapping[str, object],
    own: str,
    source: str | None,
    quiet: bool,
) -> None:
    """:func:`warn_self_extras` for the base list *base*, of the
    table *source* (``None``: not checked); an entry that is not PEP 508 is
    left to who assembles it."""
    if source is None:
        return
    parsed: list[Requirement] = []
    for text in base:
        try:
            parsed.append(parse_requirement(text, quiet=True))
        except InvalidRequirement:
            continue
    for entry, req in _distinct(parsed):
        if missing := _undeclared_of(req, own, by_extra):
            warn_undeclared_self_extras(
                log, missing, dependency=entry, declared_in=source, quiet=quiet
            )


def _distinct(reqs: Iterable[Requirement]) -> list[tuple[str, Requirement]]:
    """``(text, requirement)`` of each of *reqs* as first spelt, one per
    normalised requirement (``demo[nope]`` and ``Demo[Nope]`` are one)."""
    found: dict[str, tuple[str, Requirement]] = {}
    for req in reqs:
        same = copy.copy(req)  # normalising rebinds its attributes
        normalize_requirement(same)
        found.setdefault(str(same), (str(req), req))
    return list(found.values())


def _undeclared_of(
    req: Requirement, own: str, by_extra: Mapping[str, object]
) -> set[str]:
    """The extras *req*, if on the project *own*, names that *by_extra*
    does not declare."""
    if canonicalize_name(req.name) != own:
        return set()
    named: set[str] = {canonicalize_name(e) for e in req.extras}
    return named - set(by_extra)
