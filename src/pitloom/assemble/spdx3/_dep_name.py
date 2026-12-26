# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The package a declared dependency string names, or that it names none.

Text with no PEP 508 name (``https://user:password@h/x.whl``, ``-e
git+https://...``) that looks like an address becomes nothing in an SBOM: not
a name, a PURL, an id or a registry key, as it may hold a credential, and
normalising it changes the credential's form; any other (``no simple name``)
is a name as written. Of text that
names a package and holds a credential in its version or marker
(``foo===https://user:password@h/x``), which name no URL, the name alone is
used.

See also: :mod:`pitloom.assemble.spdx3._dep_groups` and
:mod:`pitloom.assemble.spdx3.document` (which leave such text out).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable

from packaging.requirements import InvalidRequirement

from pitloom.core.pep508 import parse_requirement
from pitloom.core.url_masking import find_url_credentials
from pitloom.messages.dependencies import (
    warn_dependency_credential,
    warn_nameless_dependency,
)

log = logging.getLogger(__name__)

__all__ = ["dependency_name", "named_dependencies"]

#: A PEP 508 name: letters, digits, ``.``, ``_`` and ``-``, starting and ending
#: with a letter or digit, then the end or a character that opens a specifier,
#: extras, marker or URL (so ``invalid package name`` has no name).
_NAME_AT_START = re.compile(
    r"\s*([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)(?=\s*(?:[<>=!~;@(\[,]|$))"
)

#: What an address holds, and a name none: text with one may hold a credential.
_ADDRESS_MARK = re.compile(r"[@:/\\%?]")
#: What follows the name in a direct reference: its extras, then ``@``.
_URL_AFTER_NAME = re.compile(r"\s*(?:\[[^\]]*\]\s*)?@")


def dependency_name(dep: str) -> str | None:
    """The bare package name of *dep*, a PEP 508 requirement; of text that
    does not parse as one (an over-long number in a marker, a stray
    operator), the run of name characters PEP 508 allows at its start, else the
    text as written; ``None`` for one that looks like an address
    (:data:`_ADDRESS_MARK`) or is blank."""
    try:
        return parse_requirement(dep).name
    except InvalidRequirement:
        named = _NAME_AT_START.match(dep)
        if named:
            return named.group(1)
        return None if _ADDRESS_MARK.search(dep) else dep.strip() or None


def _holds_credential(text: str) -> bool:
    """Whether *text* holds a URL's user information or secret parameter, or
    a word of it is an scp-style address with a password."""
    return any(
        hit.kind in ("secret", "scp")
        for part in dict.fromkeys((text, *text.split()))
        for hit in find_url_credentials(part, account=True, embedded=True)
    )


def _without_credential(dep: str, name: str) -> str:
    """*dep*, which names the package *name*, less a version or marker that
    holds a credential: *name* alone, with its URL for a direct reference
    (whose URL no element holds)."""
    if not _holds_credential(dep):
        return dep
    if not _URL_AFTER_NAME.match(dep, dep.index(name) + len(name)):
        return name
    try:
        req = parse_requirement(dep, quiet=True)
    except InvalidRequirement:
        return dep
    return f"{name} @ {req.url}" if _holds_credential(str(req.marker or "")) else dep


def named_dependencies(
    dependencies: Iterable[str], *, said: set[str] | None = None
) -> list[str]:
    """The strings of *dependencies* that name a package
    (:func:`dependency_name`), in order, a version or marker that holds a
    credential taken off (:func:`_without_credential`); each other one is
    left out of the SBOM. Either has one ``WARNING:``
    (``requirement-invalid``) per distinct text in the memo *said* (one of
    its own when ``None``)."""
    memo = set() if said is None else said
    named: list[str] = []
    for dep in dependencies:
        name = dependency_name(dep)
        kept = None if name is None else _without_credential(dep, name)
        if kept is not None:
            named.append(kept)
        if kept == dep or dep in memo:
            continue
        memo.add(dep)
        if name is None:
            warn_nameless_dependency(log, dep)
        else:
            warn_dependency_credential(log, name)
    return named
