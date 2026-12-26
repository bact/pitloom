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

import logging
from collections.abc import Iterable, Mapping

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
    it, a repeated entry once."""
    for extra in sorted(by_extra):
        entries = {str(req): req for req in by_extra[extra]}
        for entry, req in entries.items():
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
    entries: dict[str, Requirement] = {}
    for text in base:
        try:
            req = parse_requirement(text, quiet=True)
        except InvalidRequirement:
            continue
        entries[str(req)] = req
    for entry, req in entries.items():
        if missing := _undeclared_of(req, own, by_extra):
            warn_undeclared_self_extras(
                log, missing, dependency=entry, declared_in=source, quiet=quiet
            )


def _undeclared_of(
    req: Requirement, own: str, by_extra: Mapping[str, object]
) -> set[str]:
    """The extras *req*, if on the project *own*, names that *by_extra*
    does not declare."""
    if canonicalize_name(req.name) != own:
        return set()
    named: set[str] = {canonicalize_name(e) for e in req.extras}
    return named - set(by_extra)
