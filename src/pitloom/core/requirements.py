# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""PEP 508 dependency strings as a built wheel's ``Requires-Dist`` lists
them: names canonicalized, extras tagged ``extra == "x"``.

No Pitloom imports but :mod:`pitloom.logging_config` and
:mod:`pitloom.core.pep508`, so any extractor can use it without an import
cycle through :mod:`pitloom.core.models`.

See also: :mod:`pitloom.core._extra_expansion` (self-references).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping

from hatchling.metadata.utils import normalize_requirement
from packaging.markers import InvalidMarker
from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

from pitloom.core._extra_expansion import (
    Expansion,
    ExpansionOverCap,
    add_marker,
    with_marker,
)
from pitloom.core.pep508 import is_over_cap, parse_requirement
from pitloom.messages.dependencies import (
    Cause,
    warn_extra_gate_ambiguous,
)
from pitloom.messages.dependencies import (
    warn_skipped_dependency as say_skipped_dependency,
)
from pitloom.messages.dependencies import (
    warn_skipped_extra_entry as say_skipped_extra_entry,
)
from pitloom.messages.files import warn_over_cap

log = logging.getLogger(__name__)

__all__ = [
    "add_marker",
    "flatten_optional_dependencies",
    "normalize_dependency_specifier",
    "warn_joined_extra_entry",
    "warn_skipped_dependency",
    "warn_skipped_extra_entry",
]


def warn_skipped_dependency(
    source: str,
    entry: object,
    cause: Cause,
    *,
    failure: BaseException | None = None,
    source_kind: str | None = None,
    quiet: bool = False,
) -> None:
    """``WARNING:`` that the dependency *entry* declared in *source* (e.g.
    ``Poetry``) is not listed, its line picked by *cause*
    (:func:`pitloom.messages.dependencies.warn_skipped_dependency`: the
    same *failure* and *source_kind*). Silent when *quiet*."""
    say_skipped_dependency(
        log,
        cause,
        dependency=entry,
        declared_in=source,
        failure=failure,
        source_kind=source_kind,
        quiet=quiet,
    )


def warn_skipped_extra_entry(
    source: str,
    extra: str,
    entry: object,
    cause: Cause,
    *,
    failure: BaseException | None = None,
    quiet: bool = False,
) -> None:
    """``WARNING:`` that *entry* of *extra* declared in *source* (e.g.
    ``optional-dependencies``) is not used, its line picked by *cause*
    (:func:`pitloom.messages.dependencies.warn_skipped_extra_entry`): the
    one wording every route shares. Silent when *quiet*."""
    say_skipped_extra_entry(
        log,
        cause,
        extra=extra,
        dependency=entry,
        declared_in=source,
        failure=failure,
        quiet=quiet,
    )


def warn_joined_extra_entry(entry: str, extras: Iterable[str]) -> None:
    """``WARNING:`` that *entry*, requiring several *extras* together (a
    requirement with an extra marker of its own, declared in another
    extra), is recorded as optional for any of them. Read when the
    document is assembled, so never from a read whose value is discarded
    (no *quiet*)."""
    warn_extra_gate_ambiguous(log, dependency=entry, extras=list(extras))


def normalize_dependency_specifier(dep: str, *, quiet: bool = False) -> str:
    """Return *dep* with its package name and extras canonicalized to PEP
    503 form, its specifier and marker spelt as ``packaging`` spells them;
    *dep* as it is when not PEP 508 (*quiet* silences the nesting-cap
    ``WARNING:``)."""
    try:
        req = parse_requirement(dep, quiet=quiet)
    except InvalidRequirement:
        return dep
    normalize_requirement(req)
    return str(req)


def flatten_optional_dependencies(
    base: Iterable[str],
    optional: Mapping[str, Iterable[str]] | None,
    project_name: str | None = None,
    *,
    source: str,
    quiet: bool = False,
) -> list[str]:
    """*base* followed by each extra's requirements, tagged ``extra == "x"``.

    The shape of a built wheel's ``Requires-Dist``. Extras are ordered by
    their PEP 685 canonical name (two spellings of one extra merge), each
    extra's requirements in declared order, a repeated string once. An
    existing marker is kept: ``x; python_version < "3.11"`` in extra ``e``
    becomes ``x; python_version < "3.11" and extra == "e"``. A requirement
    that is not valid PEP 508 is skipped with a ``WARNING:``, since it
    cannot be tagged and left bare it would read as a required dependency;
    so is one whose tagged marker nests over
    :data:`~pitloom.core.pep508.MAX_MARKER_NESTING`. ``None`` (no table)
    and ``{}`` (an empty table) add nothing.

    A requirement on *project_name* itself (``demo[dev]`` in extra ``all``)
    is expanded Pitloom's own way: replaced by the requirements of the
    extras it names, transitively, in canonical extra-name order, its own
    marker joined to theirs. It names no extra: it adds nothing. It names
    an extra not declared: that extra is skipped with a ``WARNING:``. A
    cycle of self-references is dropped where it closes (an extra already
    being expanded adds nothing again), with one ``WARNING:`` per cycle.
    An expansion over :data:`~pitloom.core._extra_expansion.MAX_EXPANSION_ENTRIES` or
    :data:`~pitloom.core._extra_expansion.MAX_EXPANSION_MARKERS`, or joining
    a marker nesting over :data:`~pitloom.core.pep508.MAX_MARKER_NESTING`,
    is not done: every self-reference is kept as declared, with one ``WARNING:``.

    No build backend writes exactly these strings: Hatchling 1.32.3 drops
    the self-reference's marker and fails the build on a cycle; setuptools
    and flit_core keep ``demo[dev]`` as declared. The routes reading a
    wheel's ``Requires-Dist`` therefore list other strings, but every route
    assembles the same edges (each requirement's extras, the
    self-reference's gate included).

    *source* names the table in each ``WARNING:`` (e.g. ``extras_require``,
    see :func:`warn_skipped_extra_entry`); *quiet* silences them.
    """
    by_extra = _parse_extras(optional, source, quiet)
    texts = {extra: [str(req) for req in reqs] for extra, reqs in by_extra.items()}
    own = canonicalize_name(project_name) if project_name else None
    if own is not None:
        _warn_undeclared_self_extras(by_extra, own, source, quiet)
        expansion = Expansion(by_extra, own)
        try:
            texts = expansion.texts()
        except ExpansionOverCap as over:
            if not quiet:
                warn_over_cap(log, over.cap, source, "self-references kept as declared")
        else:
            _warn_cycles(expansion, source, quiet)
    flat = list(base)
    for extra in sorted(texts):
        tag = f'extra == "{extra}"'
        seen: set[str] = set()
        for text in texts[extra]:
            try:
                tagged = normalize_dependency_specifier(with_marker(text, tag))
            except InvalidMarker as exc:
                warn_skipped_extra_entry(
                    source, extra, text, "marker", failure=exc, quiet=quiet
                )
                continue
            except InvalidRequirement:
                warn_skipped_extra_entry(
                    source, extra, text, "not-pep-508", quiet=quiet
                )
                continue
            if tagged not in seen:
                seen.add(tagged)
                flat.append(tagged)
    return flat


def _parse_extras(
    optional: Mapping[str, Iterable[str]] | None, source: str, quiet: bool
) -> dict[str, list[Requirement]]:
    """*optional*'s requirements parsed, by canonical extra name; one that
    is not valid PEP 508 is skipped with a ``WARNING:`` (one over a cap with
    its ``over-cap`` one alone)."""
    by_extra: dict[str, list[Requirement]] = {}
    for extra, requirements in (optional or {}).items():
        name = canonicalize_name(extra)
        parsed = by_extra.setdefault(name, [])
        for text in requirements:
            try:
                parsed.append(parse_requirement(text, quiet=quiet))
            except InvalidRequirement:
                said = quiet or is_over_cap(text)
                warn_skipped_extra_entry(source, name, text, "not-pep-508", quiet=said)
    return by_extra


def _warn_undeclared_self_extras(
    by_extra: dict[str, list[Requirement]], own: str, source: str, quiet: bool
) -> None:
    """Warn of each extra a requirement on the project *own* names but
    *by_extra* does not declare, once, in the extra listing it."""
    for extra in sorted(by_extra):
        for req in by_extra[extra]:
            if canonicalize_name(req.name) != own:
                continue
            for missing in sorted({canonicalize_name(e) for e in req.extras}):
                if missing not in by_extra:
                    warn_skipped_extra_entry(
                        source,
                        extra,
                        str(req),
                        "undeclared-extra",
                        quiet=quiet,
                    )


def _warn_cycles(expansion: Expansion, source: str, quiet: bool) -> None:
    """One skipping ``WARNING:`` per cycle of self-references the
    *expansion* dropped (:meth:`~pitloom.core._extra_expansion.Expansion.cycles`)."""
    for extra, entry, _members in expansion.cycles():
        warn_skipped_extra_entry(source, extra, entry, "cycle", quiet=quiet)
