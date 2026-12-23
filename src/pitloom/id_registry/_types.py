# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Types and helper routines for Loom ID registry management.

See also: :mod:`pitloom.id_registry._registry` for ``IdRegistry`` itself,
:mod:`pitloom.id_registry._format` for the file format,
:mod:`pitloom.id_registry._generate` for the indexing that uses the file
traversal here, :mod:`pitloom.id_registry._harvest` for harvest helpers,
:mod:`pitloom.id_registry._session` for claims,
:mod:`pitloom.id_registry.resolve` for registry resolution.
"""

from __future__ import annotations

import logging
import os
import stat
import unicodedata
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from packaging.utils import canonicalize_name, canonicalize_version

from pitloom.core.file_hash import stated_sha256_hex
from pitloom.core.given_path import given_spelling
from pitloom.core.hub_areas import is_hub_model_id
from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.core.path_probe import is_missing_errno, stat_if_present
from pitloom.core.pep440 import parse_version
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.core.unkept_params import mask_value
from pitloom.core.walk_rules import IGNORED_DIR_NAMES, SameFile
from pitloom.messages import emit
from pitloom.messages.files import (
    INPUT_USE,
    dir_unlistable_error,
    file_unreadable_error,
    warn_dir_unlistable,
    warn_file_unreadable,
)
from pitloom.messages.id_registry_ids import (
    INDEX_PATH_NO_EFFECT,
    SKIPPED_PATH_LINE,
)
from pitloom.messages.targets import input_not_found
from pitloom.messages.text import warn_registry_file_name

log = logging.getLogger("pitloom.id_registry")

__all__ = [
    "AI_PACKAGE_TYPE",
    "DATASET_PACKAGE_TYPE",
    "DEFAULT_ID_REGISTRY_FILENAME",
    "FILE_TYPE",
    "PACKAGE_TYPE",
    "RegistryEntry",
    "_REGISTRY_VERSION",
    "_element_key",
    "_iter_files",
    "_require_names",
    "_unstorable_name_error",
    "held_entry",
    "is_utf8_text",
    "model_name_key",
    "package_key",
    "package_version_key",
    "split_package_key",
    "sha256_file",
    "stated_key",
    "type_id_prefix",
    "warn_unreadable_file",
]

#: What an ``id generate`` read or listing is for, in the shared ``FILE=``
#: and ``DIR=`` warnings.
_PURPOSE = "for ID registry indexing"

#: The suggested registry file name. There is no default registry: nothing
#: looks for this file, and ``id generate`` leaves out only the declared
#: registry (by identity, whatever its name).
DEFAULT_ID_REGISTRY_FILENAME = "loom-id-registry.json"

#: SPDX 3 compact types the registry keys elements by. A directory is a
#: ``software_File`` too (``software_fileKind == directory``).
FILE_TYPE = "software_File"
PACKAGE_TYPE = "software_Package"
AI_PACKAGE_TYPE = "ai_AIPackage"
DATASET_PACKAGE_TYPE = "dataset_DatasetPackage"

#: Version 4: a ``software_Package`` key holds the package's version.
_REGISTRY_VERSION = 4

#: The texts that state no version (Pitloom's ``unknown``, SPDX's
#: ``NOASSERTION``, blank), compared stripped and case-folded.
_NO_VERSION = frozenset({"", UNKNOWN_VERSION, "noassertion"})


@dataclass
class RegistryEntry:
    """One registered element: its stable ``spdxId`` and, when known, the
    SHA-256 of its content (lowercase hex).

    ``sha256`` is ``None`` when there is no hash; ``""`` is never a hash
    and is rejected, so "no hash" has one spelling.
    """

    spdx_id: str
    sha256: str | None = None

    def __post_init__(self) -> None:
        if self.sha256 is not None:
            if not self.sha256:
                raise InternalError("RegistryEntry.sha256 must be None or non-empty")
            self.sha256 = self.sha256.lower()


def package_version_key(version: str | None) -> str | None:
    """The version part of a :data:`PACKAGE_TYPE` key: *version*'s canonical
    PEP 440 form (:func:`packaging.utils.canonicalize_version` of
    :func:`~pitloom.core.pep440.parse_version`, so ``1.0``, ``1.0.0``,
    ``v1.0`` and ``01.00`` are all ``1``), else *version* as given when it
    does not parse (a ``===`` string, an overlong number), NFC; ``None``
    when it states no version (``None``, blank, ``unknown``,
    ``NOASSERTION``, in any case). Two stated versions get one part exactly
    when :func:`pitloom.extract.lock.common.is_same_version` calls them the
    same release, but for an NFC/NFD pair of one unparsable text."""
    if version is None or version.strip().casefold() in _NO_VERSION:
        return None
    parsed = parse_version(version)
    text = version if parsed is None else canonicalize_version(parsed)
    return unicodedata.normalize("NFC", text)


def package_key(name: str, version: str | None) -> str:
    """The :data:`PACKAGE_TYPE` key of the package *name* at *version*:
    the PEP 503 name (:func:`packaging.utils.canonicalize_name`), a ``%``
    or ``@`` in it percent-encoded (``%25``, ``%40``) so the first ``@`` is
    always the separator, then ``@`` and :func:`package_version_key` when a
    version is stated; NFC. A key with no version (``requests``) never
    matches a versioned one (``requests@2.31``): each release is its own
    package."""
    encoded = canonicalize_name(name).replace("%", "%25").replace("@", "%40")
    part = package_version_key(version)
    return unicodedata.normalize(
        "NFC", encoded if part is None else f"{encoded}@{part}"
    )


def model_name_key(name: str) -> str:
    """The :data:`AI_PACKAGE_TYPE` key of a model that has no path key (a
    Hugging Face model, a model with no file below the root): *name*, in
    lower case when it is a Hub model's repository id with an owner
    (``owner/name``: :func:`~pitloom.core.hub_areas.is_hub_model_id`), as
    the Hub compares ids, so ``Org-A/Llama`` and ``org-a/llama`` are one
    key. Any other name is kept as given: one with no owner (a plain name;
    a file's stem, which holds no ``/``), since the Hub names every model
    with its owner and two such names may differ only in case; and one
    whose first part the Hub reserves (``models/Foo.gguf``,
    ``datasets/Squad``), which names no Hub model and is as often a path.
    Every route that keys a model by a name it was given does it through
    here; a path key is never folded."""
    return name.lower() if "/" in name and is_hub_model_id(name) else name


def split_package_key(key: str) -> tuple[str, str | None]:
    """The name and version a :data:`PACKAGE_TYPE` key, stored or typed
    (``-e NAME@VERSION``), states: split at its first ``@``, ``%40`` and
    ``%25`` decoded in the name; no version without an ``@``. Its
    :func:`package_key` is the key normalised."""
    name, separator, version = key.partition("@")
    decoded = name.replace("%40", "@").replace("%25", "%")
    return decoded, (version if separator else None)


def _element_key(*, type_name: str, name: str) -> tuple[str, str]:
    """Return the registry key ``(type_name, name)`` for an element.

    The one place a key is normalised: a :data:`PACKAGE_TYPE` key is rebuilt
    by :func:`package_key` from what it states (:func:`split_package_key`),
    so a declared ``"PyYAML@6.0"`` and a looked-up ``"pyyaml@6"`` hit one
    entry, and normalising a key again changes nothing; then every name is
    NFC, so a macOS (NFD) spelling and a Linux (NFC) one hit one entry.
    Nothing else is case-folded. Keyword-only: both arguments are ``str``,
    so a swapped positional call would still type-check.
    """
    if type_name == PACKAGE_TYPE:
        name = package_key(*split_package_key(name))
    return (type_name, unicodedata.normalize("NFC", name))


def stated_key(type_name: str, name: str) -> str:
    """The key *name* of *type_name* as an entry is written under it: a name
    (and a package's version) as an SBOM states it, the value of a ``code``
    or ``model_key`` parameter masked
    (:func:`~pitloom.core.unkept_params.mask_value`); a file's, its path, as
    it is. Every writer of a name goes through it; a path key of another
    type (:attr:`~pitloom.id_registry.keys.LookupKey.path`) does not."""
    if type_name == FILE_TYPE:
        return name
    if type_name != PACKAGE_TYPE:
        return mask_value(name)
    stated, version = split_package_key(name)
    return package_key(mask_value(stated), version and mask_value(version))


def held_entry(
    elements: Mapping[tuple[str, str], RegistryEntry], type_name: str, name: str
) -> RegistryEntry | None:
    """The entry of *name* under *type_name* in *elements*: under *name* as
    given (a path, or a name an earlier Pitloom wrote), else under its
    :func:`stated_key`."""
    for key in (name, stated_key(type_name, name)):
        entry = elements.get(_element_key(type_name=type_name, name=key))
        if entry is not None:
            return entry
    return None


def _require_names(names: Sequence[str]) -> None:
    """Raise ``TypeError`` when *names* is one ``str``: a ``str`` is a
    ``Sequence[str]`` too, and would be tried character by character."""
    if isinstance(names, str):
        raise TypeError("names must be a sequence of names, not one str")


def sha256_file(path: Path) -> str:
    """Return the SHA-256 an SBOM states for the file at *path*, in hex: its
    contents' digest, or for a Git LFS pointer its ``oid``, so a pointer
    and the content it stands for share one registry hash
    (:func:`~pitloom.core.file_hash.stated_sha256_hex`, streamed, never
    read whole). Not the raw bytes' digest: that is
    :func:`~pitloom.core.file_hash.sha256_digest`."""
    return stated_sha256_hex(path)


def type_id_prefix(type_name: str) -> str:
    """Return the spdxId fragment prefix for a compact type name: the part
    after the first ``_`` (``software_File`` -> ``File``), else the name."""
    _, _, rest = type_name.partition("_")
    return rest or type_name


def _is_eligible_file(
    file_path: Path,
    seen: set[Path],
    exclude: SameFile | None,
) -> bool:
    """Check if a path is an eligible, unvisited file for registry indexing.

    Ignored directories never reach it (the walk prunes them and a PATH
    naming one is skipped up front). *exclude* matches the declared
    registry file, which is never indexed.
    A ``stat()`` failure other than absence raises (see
    :func:`~pitloom.core.path_probe.stat_if_present`).
    """
    if file_path in seen:
        return False
    file_stat = stat_if_present(file_path)
    if file_stat is None or not stat.S_ISREG(file_stat.st_mode):
        return False
    return exclude is None or not exclude.matches(file_path, file_stat)


def _shown(path: str | os.PathLike[str], project_root: Path) -> str:
    """*path* as the ``FILE=``/``DIR=`` warnings show it: relative to
    *project_root* in POSIX form, as ``loom project`` shows it, else as
    given (a path outside the project)."""
    try:
        return Path(path).relative_to(project_root).as_posix()
    except ValueError as exc:
        reraise_internal(exc)
        return os.fspath(path)


def warn_unreadable_file(
    path: Path, project_root: Path, error: OSError | ValueError
) -> None:
    """Log the ``FILE=`` warning for *path*, which ``id generate`` could
    not read (``file-unreadable``), or whose name a registry cannot hold
    (``text-malformed/registry``, *error* a ``ValueError``), and leaves out
    of the index; nothing for one gone since it was listed (absent)."""
    shown = _shown(path, project_root)
    if isinstance(error, ValueError):
        warn_registry_file_name(log, path=shown)
    elif not is_missing_errno(error):
        warn_file_unreadable(log, error, file=shown, use=_PURPOSE)


def _walk_files(root: Path, project_root: Path, strict: bool = True) -> list[Path]:
    """Every file name below the directory *root*, sorted as ``Path``s; a
    directory named in :data:`~pitloom.core.walk_rules.IGNORED_DIR_NAMES`
    is pruned, a symlink to a directory is not followed, and one that
    cannot be listed gets the ``dir-unlistable`` warning (one gone since it
    was found, none). *root* itself failing to list raises when *strict*,
    else gets that warning too."""

    def _warn_unlistable(error: OSError) -> None:
        if strict and error.filename == os.fspath(root):
            raise error
        if not is_missing_errno(error):
            shown = _shown(error.filename, project_root)
            warn_dir_unlistable(log, error, directory=shown, use=_PURPOSE)

    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, onerror=_warn_unlistable):
        dirnames[:] = [name for name in dirnames if name not in IGNORED_DIR_NAMES]
        found.extend(Path(dirpath, name) for name in filenames)
    found.sort()
    return found


def is_utf8_text(text: str) -> bool:
    """Whether *text* encodes as UTF-8: not when it holds a lone surrogate
    (a non-UTF-8 file name read by ``surrogateescape``, or a JSON ``\\ud800``
    escape), which the canonical-JSON save cannot write."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _unstorable_name_error(path: Path, project_root: Path) -> ValueError | None:
    """The error for a *path* whose registry name is not UTF-8 encodable (a
    surrogate-escaped OS file name), else ``None``: a registry file is
    UTF-8 JSON and cannot hold it."""
    if is_utf8_text(_shown(path, project_root)):
        return None
    return ValueError("unstorable name")


def _skipped_name_in(root: Path, project_root: Path, is_dir: bool) -> str | None:
    """The first ignored directory name in an explicit PATH *root* below the
    project (its own name too when a directory), else ``None``; such a path
    indexes nothing."""
    try:
        parts = root.relative_to(project_root).parts
    except ValueError as exc:
        reraise_internal(exc)
        return None
    return next(
        (part for part in parts[: None if is_dir else -1] if part in IGNORED_DIR_NAMES),
        None,
    )


def _path_root(raw_path: Path, project_root: Path) -> Path:
    """The place a PATH names: as given when absolute, else below
    *project_root*."""
    return raw_path if raw_path.is_absolute() else project_root / raw_path


def _root_stat(
    root: Path, project_root: Path, explicit: bool, shown: str | os.PathLike[str]
) -> os.stat_result | None:
    """The status of the PATH *root* (named *shown*); ``None`` when it names
    nothing to read (said where :func:`_root_files` says so)."""
    try:
        root_stat = stat_if_present(root)
    except OSError as exc:
        if explicit:
            raise file_unreadable_error(exc, file=shown, use=INPUT_USE) from exc
        warn_unreadable_file(root, project_root, exc)
        return None
    # Absent: an explicit PATH is an input that is not there; a default root
    # the caller chose (gone since) is absent data, said nothing of.
    if root_stat is None and explicit:
        raise input_not_found("PATH", shown)
    return root_stat


def _root_files(
    root: Path, project_root: Path, explicit: bool, shown: str | os.PathLike[str]
) -> Iterable[Path]:
    """The files the PATH *root* (named *shown*) names: see
    :func:`_root_candidates`."""
    root_stat = _root_stat(root, project_root, explicit, shown)
    if root_stat is None:
        return ()
    is_dir = stat.S_ISDIR(root_stat.st_mode)
    skipped = _skipped_name_in(root, project_root, is_dir)
    if skipped is not None:
        emit(
            log,
            INDEX_PATH_NO_EFFECT,
            logging.WARNING,
            line=SKIPPED_PATH_LINE,
            path=shown,
            name=skipped,
        )
        return ()
    try:
        if is_dir:
            return _walk_files(root, project_root, explicit)
        if stat.S_ISREG(root_stat.st_mode):
            with open(root, "rb"):  # a read failure raises
                pass
    except OSError as exc:
        if not explicit:
            warn_unreadable_file(root, project_root, exc)
            return ()
        # Gone since it was found: not there, as above.
        if is_missing_errno(exc):
            raise input_not_found("PATH", shown) from exc
        if is_dir:
            raise dir_unlistable_error(exc, directory=shown, use=_PURPOSE) from exc
        raise file_unreadable_error(exc, file=shown, use=_PURPOSE) from exc
    return [root]


def _root_candidates(
    raw_path: Path, project_root: Path, explicit: bool
) -> Iterable[Path]:
    """The files a PATH names: itself, or the walk below a directory; empty,
    with a warning, when it has an ignored directory name below the project.

    When *explicit* (given by the user), a PATH that is not there is
    ``input-not-found``, and one that cannot be read or listed
    ``file-unreadable`` or ``dir-unlistable``, each naming it as given; an
    implicit default root that is not there is left out silently, and one
    that cannot be read or listed gets the shared ``FILE=`` / ``DIR=``
    warning and is left out."""
    return _root_files(
        _path_root(raw_path, project_root),
        project_root,
        explicit,
        given_spelling(raw_path),
    )


def _eligible_files(
    candidates: Iterable[Path],
    project_root: Path,
    seen: set[Path],
    excluded: SameFile | None,
) -> Iterator[Path]:
    """Yield the *candidates* that are storable, readable, new and not the
    *excluded* file, warning about each one that is not; record them in *seen*."""
    for file_path in candidates:
        name_error = _unstorable_name_error(file_path, project_root)
        if name_error is not None:
            warn_unreadable_file(file_path, project_root, name_error)
            continue
        try:
            eligible = _is_eligible_file(file_path, seen, excluded)
        except OSError as exc:
            warn_unreadable_file(file_path, project_root, exc)
            continue
        if eligible:
            seen.add(file_path)
            yield file_path


def _iter_files(
    paths: list[Path],
    project_root: Path,
    exclude: Path | None = None,
    *,
    explicit: bool = True,
) -> Iterator[Path]:
    """Yield every regular file under *paths* in deterministic order,
    except the *exclude* file (the declared registry, matched by identity).

    A path with an ignored directory name below the project is skipped
    with a warning. A missing path raises ``input-not-found``
    (``FileNotFoundError``), and one that cannot be ``stat()``-ed or read
    (a directory: listed) a ``ValueError`` (``file-unreadable``,
    ``dir-unlistable``), each naming it as given, on every Python version,
    unless *explicit* is false (an implicit default root: left out, with a
    ``FILE=``/``DIR=`` warning when it cannot be read). Below a directory path,
    a file that cannot be ``stat()``-ed is skipped with the shared
    ``FILE=`` warning, a directory that cannot be listed with the
    ``DIR=`` one, as ``loom project`` does."""
    seen: set[Path] = set()
    given: set[tuple[Path, str]] = set()
    excluded = None if exclude is None else SameFile(exclude)
    for raw_path in paths:
        # A PATH given twice (the same place, spelt alike) is walked, and
        # said, once; one spelling of two places is two PATHs.
        root = os.path.normpath(_path_root(raw_path, project_root))
        place = (Path(root), os.fspath(given_spelling(raw_path)))
        if place in given:
            continue
        given.add(place)
        yield from _eligible_files(
            _root_candidates(raw_path, project_root, explicit),
            project_root,
            seen,
            excluded,
        )
