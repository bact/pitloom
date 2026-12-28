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
(``foo===https://user:password@h/x``), which name no URL, the name and the
extras alone are used.

See also: :mod:`pitloom.assemble.spdx3._dep_groups` and
:mod:`pitloom.assemble.spdx3.document` (which leave such text out).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable

from packaging.requirements import InvalidRequirement

from pitloom.core.extra_gate import MarkerShapeError, read_gate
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


def _gate_marker(marker: str) -> str:
    """The extra gate of *marker* as a marker of its own (`` ; extra ==
    "e"``), which :func:`~pitloom.core.extra_gate.read_gate` reads as it
    reads *marker*; empty when there is none, it cannot be isolated, or an
    extra in it holds a credential."""
    try:
        gate, joined, _ = read_gate(marker)
    except MarkerShapeError:
        return ""
    if gate is None or any(map(_holds_credential, gate)):
        return ""
    # A marker's string holds no quote of its own kind, so never both kinds.
    tests = {
        extra: f"extra == '{extra}'" if '"' in extra else f'extra == "{extra}"'
        for extra in sorted(gate)
    }
    together = " and ".join(tests[extra] for extra in tests if extra in joined)
    alone = [tests[extra] for extra in tests if extra not in joined]
    return f" ; {' or '.join(filter(None, (together, *alone)))}"


def _without_credential(dep: str, name: str) -> str:
    """*dep*, which names the package *name*, less a version or marker that
    holds a credential: *name*, the extras it requests and those that gate it
    (:func:`_gate_marker`), with its URL for a direct reference (whose URL no
    element holds)."""
    if not _holds_credential(dep):
        return dep
    try:
        req = parse_requirement(dep, quiet=True)
    except InvalidRequirement:
        is_reference = _URL_AFTER_NAME.match(dep, dep.index(name) + len(name))
        return dep if is_reference else name
    marker = str(req.marker or "")
    if req.url is not None and not _holds_credential(marker):
        return dep
    requested = f"[{','.join(sorted(req.extras))}]" if req.extras else ""
    url = "" if req.url is None else f" @ {req.url}"
    return f"{name}{requested}{url}{_gate_marker(marker)}"


def named_dependencies(
    dependencies: Iterable[str], *, said: set[str] | None = None
) -> list[str]:
    """The strings of *dependencies* that name a package
    (:func:`dependency_name`), in order, a version or marker that holds a
    credential taken off (:func:`_without_credential`); each other one is
    left out of the SBOM. Either has one ``WARNING:``
    (``requirement-invalid``) per distinct text, or per name for one whose
    line shows no more, in the memo *said* (one of its own when ``None``)."""
    memo = set() if said is None else said
    named: list[str] = []
    for dep in dependencies:
        name = dependency_name(dep)
        kept = None if name is None else _without_credential(dep, name)
        if kept is not None:
            named.append(kept)
        gated = kept is not None and " ; " in kept
        shown = dep if name is None else f"{name}\n{gated}"
        if kept == dep or shown in memo:
            continue
        memo.add(shown)
        if name is None:
            warn_nameless_dependency(log, dep)
        else:
            warn_dependency_credential(log, name, gated=gated)
    return named
