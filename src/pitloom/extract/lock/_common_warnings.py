# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Shared ``WARNING:`` message helpers for lock/pin file extractors.

Every extractor's own malformed-entry/non-registry-source/missing-field
warning is said identically by routing through one of these instead of
hand-rolling a similarly-worded message per format -- see AGENTS.md's
"Recurring bug patterns" for why wording drift across siblings is worth
avoiding. Each one says a catalogued line of
:mod:`pitloom.messages.lock_files`, the lock named by its file name. Every
name here is re-exported from :mod:`pitloom.extract.lock.common`.

An entry skipped because Pitloom does not support it (a source no
registry pin states, a version that is not one exact version) is also
noted, by its package, in the list :func:`unsupported_entries` opens around
one read of a lock (the cascade's): the lock's ``partial`` outcomes.
A package pinned at several versions is noted, with them, in the list
:func:`several_versions_entries` opens the same way: the lock's held
conflict records (:func:`pitloom.core.lock_origin.lock_conflicts`).
"""

from __future__ import annotations

import logging
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Literal

from packaging.utils import canonicalize_name

from pitloom.core.locked_conflict import SeveralVersions
from pitloom.messages.lock_files import (
    ENTRY_NO_NAME_LINE,
    FORMAT_MARKER_LINE,
    NAME_LINE,
    NOT_TABLE_LINE,
    SOURCE_LINE,
    TOP_KEY_LIST_LINE,
    TOP_KEY_TABLE_LINE,
    VERSION_LINE,
    VERSIONS_LINE,
    Said,
    say_lock_entry,
    say_lock_file,
)

log = logging.getLogger(__name__)

__all__ = [
    "note_several_versions",
    "note_unsupported_entry",
    "several_versions_entries",
    "several_versions_names",
    "unsupported_entries",
    "unsupported_names",
    "warn_conflicting_versions",
    "warn_malformed_entry_not_table",
    "warn_missing_name",
    "warn_missing_version",
    "warn_non_registry_source",
    "warn_not_genuine_lock_file",
    "warn_top_level_key_wrong_type",
]

#: The packages of the entries of a read that Pitloom does not support, while
#: :func:`unsupported_entries` is open; ``None`` outside one.
_UNSUPPORTED: ContextVar[list[str] | None] = ContextVar(
    "unsupported_entries", default=None
)


@contextmanager
def unsupported_entries() -> Generator[list[str], None, None]:
    """A list that collects, in the order said, the package of each lock
    entry skipped as unsupported (:func:`note_unsupported_entry`) while it is
    open, in this thread; a new list each time, so a read interrupted
    before leaves nothing in the next."""
    found: list[str] = []
    token = _UNSUPPORTED.set(found)
    try:
        yield found
    finally:
        _UNSUPPORTED.reset(token)


def unsupported_names(found: Iterable[str]) -> tuple[str, ...]:
    """The packages of *found* (:func:`unsupported_entries`), each once by its
    PEP 503 name (the first spelling met), sorted by that name."""
    first: dict[str, str] = {}
    for name in found:
        first.setdefault(canonicalize_name(name), name)
    return tuple(first[key] for key in sorted(first))


def note_unsupported_entry(name: str) -> None:
    """Note the package *name* of a lock entry skipped as unsupported in the
    list :func:`unsupported_entries` opened; nothing when none is open."""
    found = _UNSUPPORTED.get()
    if found is not None:
        found.append(name)


#: The packages pinned at several versions a read met, while
#: :func:`several_versions_entries` is open; ``None`` outside one.
_SEVERAL: ContextVar[list[SeveralVersions] | None] = ContextVar(
    "several_versions_lock", default=None
)


@contextmanager
def several_versions_entries() -> Generator[list[SeveralVersions], None, None]:
    """A list that collects, in the order noted, each package a lock pins
    at several versions (:func:`note_several_versions`) while it is open,
    in this thread; a new list each time, as :func:`unsupported_entries`."""
    found: list[SeveralVersions] = []
    token = _SEVERAL.set(found)
    try:
        yield found
    finally:
        _SEVERAL.reset(token)


def several_versions_names(
    found: Iterable[SeveralVersions],
) -> tuple[SeveralVersions, ...]:
    """*found* (:func:`several_versions_entries`), each package once by its
    PEP 503 name (the first noted with pins, else the first), sorted by that
    name."""
    first: dict[str, SeveralVersions] = {}
    for several in sorted(found, key=lambda one: not one.versions):
        first.setdefault(canonicalize_name(several.package), several)
    return tuple(first[key] for key in sorted(first))


def note_several_versions(
    package: str, versions: tuple[str, ...], others: tuple[str, ...] = ()
) -> None:
    """Note that the lock pins *package* at the releases *versions* (one
    each, :func:`pitloom.extract.lock.common.distinct_versions`), and holds
    *others* that are no pin of the project's, in the list
    :func:`several_versions_entries` opened; nothing when none is open."""
    found = _SEVERAL.get()
    if found is not None:
        found.append(SeveralVersions(package, versions, others))


def warn_conflicting_versions(
    lock_file: str | Path,
    name: str,
    conflicting_versions: Iterable[str],
    *,
    said: Said | None = None,
) -> None:
    """Log the standard ``WARNING:`` (``lock-entry-conflict``) when multiple
    variants of the package *name* disagree on version in *lock_file*; the
    versions are listed as dropped. *said*: a per-run memo, a package
    reached twice in one walk is said once."""
    say_lock_entry(
        log,
        VERSIONS_LINE,
        file=lock_file,
        said=said,
        package=name,
        dropped=frozenset(conflicting_versions),
    )


def warn_not_genuine_lock_file(lock_path: Path, lock_key: str) -> None:
    """Log the standard ``WARNING:`` (``lock-file-wrong-format``) when a lock
    file lacks the top-level format marker *lock_key* (a dotted key such as
    ``metadata.lock-version``): not a lock of the format its name says."""
    say_lock_file(log, FORMAT_MARKER_LINE, file=lock_path, lock_key=lock_key)


def warn_non_registry_source(
    lock_file: str, name: str, source_key: str, said: Said | None = None
) -> None:
    """Log the standard ``WARNING:`` for a non-registry-sourced entry
    (VCS, local path, archive/URL -- anything a bare ``name==version``
    pin can't represent), naming *lock_file* (e.g. ``"uv.lock"``),
    *name* (the package), and *source_key* (which non-registry marker
    was found). Shared by every extractor that has a non-registry-source
    concept (`poetry.py`, `pylock.py`, `uv.py`, `pdm.py`, `pipfile.py`)
    so the wording stays identical across formats. The entry is noted as
    unsupported (:func:`note_unsupported_entry`).
    """
    note_unsupported_entry(name)
    say_lock_entry(
        log,
        SOURCE_LINE,
        file=lock_file,
        package=name,
        source_kind=source_key,
        said=said,
    )


def warn_top_level_key_wrong_type(
    lock_path: Path,
    lock_key: str,
    value: object,
    expected: Literal["list", "table"],
) -> None:
    """Log the shared ``WARNING:`` for a top-level lock-file key of the wrong
    shape (a ``packages``/``package`` key that isn't a list, a ``default``
    key that isn't a table): *value* is the value read, *expected* the shape
    the key has. Shared across formats the same way
    :func:`warn_non_registry_source` is shared for the non-registry-source
    case.
    """
    shape = TOP_KEY_LIST_LINE if expected == "list" else TOP_KEY_TABLE_LINE
    say_lock_file(log, shape, file=lock_path, lock_key=lock_key, value_type=value)


def warn_missing_version(lock_file: str, name: str, said: Said | None = None) -> None:
    """Log the shared ``WARNING:`` for an entry whose ``version`` is missing
    or not a string -- identical across every format that validates its
    ``version`` field via
    :func:`pitloom.extract.lock.common.is_usable_version`."""
    say_lock_entry(log, VERSION_LINE, file=lock_file, package=name, said=said)


def warn_malformed_entry_not_table(
    lock_file: str, lock_key: str, value: object
) -> None:
    """Log the shared ``WARNING:`` for an entry of the list *lock_key*
    (``package``, ``packages``) that isn't a table -- shared across every
    format with this malformed-entry shape."""
    say_lock_entry(
        log, NOT_TABLE_LINE, file=lock_file, lock_key=lock_key, value_type=value
    )


def warn_missing_name(lock_file: str, lock_key: str, name: object) -> None:
    """Log the shared ``WARNING:`` for an entry of *lock_key* with no name
    (*name* ``None``), or one that is not a string or no valid distribution
    name. *name* is untrusted: written cut and escaped."""
    if name is None:
        say_lock_entry(log, ENTRY_NO_NAME_LINE, file=lock_file, lock_key=lock_key)
        return
    say_lock_entry(log, NAME_LINE, file=lock_file, lock_key=lock_key, lock_value=name)
