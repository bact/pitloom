# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An installed dependency's licence files, read beside what its Core Metadata
states, or, without ``read-dependency-license-files``, when that names no licence.

The files are those its ``License-File`` headers list, by exact path (PEP
639: under ``.dist-info/licenses/``, else at the ``.dist-info`` root, where
older back-ends put them); with no header, the licence files at the
``.dist-info`` root by name (``LICENSE``, ``COPYING``, ...). Each is read
capped and confined to its ``.dist-info``.

See also: :mod:`pitloom.assemble.spdx3.deps_installed` (the caller) and
:mod:`pitloom.extract._dependency_licences` (the reading rule shared with a
project's own licence files).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Iterable, Sequence
from email import message_from_string
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

from pitloom.core._models_wheel_types import is_dist_info_path
from pitloom.core.archive_member_names import normalize_member_name
from pitloom.core.claim import KIND_PACKAGE_FILE, SourceRef
from pitloom.core.core_metadata_text import (
    distribution_metadata_text,
    installed_files,
    located,
)
from pitloom.core.installed_packages import (
    installed_distribution as get_pkg_distribution,
)
from pitloom.core.path_confine import NotOnDiskError, is_inside
from pitloom.core.stated_licence import LicenceFilesTried, StatedLicence
from pitloom.extract._core_metadata import (
    licence_classifier_names,
    stated_licence_classifiers,
)
from pitloom.extract._license import classify_license
from pitloom.extract._license_compare import source_licences, unnamed_of
from pitloom.extract._license_declared import tells_another_licence
from pitloom.extract._license_detect import (
    decode_text,
    files_past_cap,
    read_license_bytes,
    within_files_cap,
)
from pitloom.extract._license_file_name import (
    holds_the_licence,
    is_of_the_package,
    pick_license_names,
)
from pitloom.extract._license_link import link_failure, link_failures, say_unread
from pitloom.extract._license_outcomes import OUTSIDE, PastCap, Unread, tried_files
from pitloom.extract._license_relation import statement_family
from pitloom.extract._license_root_outcomes import file_outcome
from pitloom.extract._license_root_read import read_alone
from pitloom.extract._license_statement import NOT_READ, READ
from pitloom.extract._license_unread import is_unread_text, say_shipped_pointers
from pitloom.extract.env_left_out import refused_record
from pitloom.messages.metadata import warn_dependency_record_refused
from pitloom.messages.text import warn_record_partial

if TYPE_CHECKING:
    from pitloom.extract._extract_utils import CoreMetadata

__all__ = [
    "DistLicences",
    "dist_licences",
    "dist_license_files",
    "read_dist_info_file",
    "read_dist_info_text",
]

log = logging.getLogger(__name__)

#: Kinds of a Core Metadata licence that name no SPDX licence: the licence
#: files may.
_UNNAMED_KINDS = frozenset({"text", "noassertion"})


#: The folder of a project's licence texts, by the REUSE specification.
_REUSE = "LICENSES/"


def read_dist_info_file(candidate: Any, dist: Any) -> str | Unread | None:
    """The text of the installed file *candidate* (an
    :class:`importlib.metadata.PackagePath` of the distribution *dist*)
    when it is under a ``.dist-info`` and resolves inside it, whatever its
    ``RECORD`` entry spells (``..``, a symlink out)
    (:func:`~pitloom.extract._license_detect.read_license_bytes`: capped, a
    present file that is not read, one of a ZIP archive on ``sys.path`` too,
    warned about, by its ``RECORD`` entry, but for a Git LFS pointer); why, for one
    that is there and not read; else ``None``."""
    entry = str(candidate)
    if not is_dist_info_path(entry):
        return None
    dist_info = _on_disk(dist, entry.split("/", 1)[0])
    path = _on_disk(dist, entry)
    if dist_info is None or path is None:
        return say_unread(NotOnDiskError(), entry, entry)
    raw = read_license_bytes(path, dist_info, shown=entry)
    return decode_text(raw, "replace") if isinstance(raw, bytes) else raw


def read_dist_info_text(candidate: Any, dist: Any) -> str | None:
    """:func:`read_dist_info_file`, for a caller that does not ask why a file
    was not read: ``None`` then too."""
    text = read_dist_info_file(candidate, dist)
    return text if isinstance(text, str) else None


def _on_disk(dist: Any, entry: str) -> Path | None:
    """The path of the file or directory *entry* of the distribution *dist*;
    ``None`` when it is not one of the file system (a ZIP archive on
    ``sys.path``, whose paths are :class:`zipfile.Path`)."""
    found = located(dist, entry)
    return Path(found) if isinstance(found, (str, os.PathLike)) else None


def _listed_path(dist_info: str, value: str, entries: dict[str, Any]) -> str | None:
    """The ``RECORD`` entry the ``License-File`` *value* names: under
    ``<dist_info>/licenses/`` (PEP 639), else at the ``<dist_info>`` root;
    ``None`` when neither is in *entries*, or when *value* holds a NUL
    (it names no file)."""
    if "\x00" in value:
        return None
    for path in (f"{dist_info}/licenses/{value}", f"{dist_info}/{value}"):
        if path in entries:
            return path
    return None


def _record_refused(dist: Any, *, say: bool) -> bool:
    """Whether the system refuses the ``RECORD`` of *dist*, which lists
    nothing, unless the ``METADATA`` is unread too, which has its own line;
    with *say*, a ``WARNING:`` says so."""
    read = distribution_metadata_text(dist)
    name = message_from_string(read.text).get("Name")
    record = refused_record(name) if name else None
    if record is not None and say:
        warn_dependency_record_refused(log, file=record)
    return record is not None


class InstalledFiles(NamedTuple):
    """The licence *files* of an installed distribution, and why each that is a
    link to no file is *unread*, by its path as a ``RECORD`` entry has it."""

    files: list[Any]
    unread: dict[str, Unread]


def installed_license_files(
    dist: Any, license_files: list[str], *, say_partial: str | None = None
) -> InstalledFiles:
    """The licence files of the installed distribution *dist*, in order and
    once each: for each of *license_files* (its ``License-File`` values),
    ``<dist-info>/licenses/<value>``, else ``<dist-info>/<value>``; with
    none, the licence files at the ``<dist-info>`` root by name
    (:func:`~pitloom.extract._license_file_name.pick_license_names`). Only
    entries of its ``RECORD`` count; none without a ``.dist-info``. When the
    ``RECORD`` could not be read in full, a ``WARNING:`` says so of the package
    *say_partial*, when one is given; then one the system refuses to open is
    said too, by its path. A link that leads to no file is said
    (:func:`_unread_links`)."""
    listed, partial = installed_files(dist)
    refused = not listed and _record_refused(dist, say=say_partial is not None)
    if partial and not refused and say_partial is not None:
        warn_record_partial(log, package=say_partial)
    by_entry = {str(f): f for f in listed if is_dist_info_path(str(f))}
    tops = sorted({entry.split("/", 1)[0] for entry in by_entry})
    if not tops:
        return InstalledFiles([], {})
    dist_info = tops[0]
    if license_files:
        found = [
            path
            for value in license_files
            if (path := _listed_path(dist_info, value, by_entry)) is not None
        ]
    else:
        root = {
            entry.split("/", 1)[1]: entry
            for entry in by_entry
            if entry.startswith(f"{dist_info}/") and entry.count("/") == 1
        }
        found = [root[name] for name in pick_license_names(root)]
    directory = _on_disk(dist, dist_info)
    if directory is None:
        return InstalledFiles([by_entry[entry] for entry in dict.fromkeys(found)], {})
    # dist.files leaves such a link out from Python 3.12 on
    kept = [e for e in dict.fromkeys(found) if _failure(directory, _inner(e)) is None]
    unread = _unread_links(dist, directory, license_files, [_inner(e) for e in kept])
    return InstalledFiles([by_entry[entry] for entry in kept], unread)


def dist_license_files(dist: Any, license_files: list[str]) -> list[Any]:
    """:func:`installed_license_files`, for a caller that asks for the files
    alone."""
    return installed_license_files(dist, license_files).files


def _inner(entry: str) -> str:
    """The path in the ``.dist-info`` of the ``RECORD`` *entry*."""
    return entry.split("/", 1)[1]


def _failure(directory: Path, name: str) -> OSError | None:
    """Why the path *name* in *directory*, a ``.dist-info``, is a link to no
    file (:func:`~pitloom.extract._license_link.link_failure`). Nothing outside
    it is looked at."""
    if normalize_member_name(name).status == "unsafe":
        return None
    path = directory / name
    parent, root = (Path(os.path.realpath(one)) for one in (path.parent, directory))
    return link_failure(path) if is_inside(parent, root) else None


def _first_failure(directory: Path, names: Iterable[str]) -> tuple[str, OSError] | None:
    """The first of *names* that has a :func:`_failure`, and it."""
    found = ((name, _failure(directory, name)) for name in names)
    return next(((name, why) for name, why in found if why is not None), None)


def _unread_links(
    dist: Any, directory: Path, license_files: list[str], found: Sequence[str]
) -> dict[str, Unread]:
    """Each licence file of *dist* that is a link to no file, said, with why, in
    *directory*, its ``.dist-info``, looked for as
    :func:`installed_license_files` looked for the ones it *found*; up to the
    cap, with those."""
    held = set(found)
    if license_files:
        paths = [(f"licenses/{one}", one) for one in license_files]
        missing = [pair for pair in paths if not held.intersection(pair)]
        first = (_first_failure(directory, pair) for pair in missing)
        failures = dict(one for one in first if one is not None)
        names = list(failures)
    else:
        failures = link_failures(directory)
        names = pick_license_names(failures)
    if not names:
        return {}
    own = [name for name in found if is_of_the_package(name)]
    metadata = message_from_string(distribution_metadata_text(dist).text)
    where = directory.name
    package = metadata["Name"] or where.partition("-")[0]
    kept = within_files_cap(own, where, subject="DIR", package=package, links=names)
    return {
        path: say_unread(failures[name], path, str(directory / name))
        for name, path in ((name, f"{where}/{name}") for name in kept[len(own) :])
    }


def _listed_as(entry: str) -> str:
    """The path of the ``RECORD`` *entry* of a licence file as the package
    lists it."""
    return entry.split("/", 1)[1].removeprefix("licenses/")


def _leads_to(
    file: StatedLicence | None, folder: Sequence[StatedLicence], beside_stated: bool
) -> bool:
    """Whether *file*, at the top, leaves the licence to those of *folder*:
    a line or two (``See the LICENSES folder.``, a copyright line) that names
    no licence but theirs, or a placeholder. A longer text LicenseID cannot
    name, and a file that could not be read (``None``), may be the licence."""
    read = None if file is None else read_alone(file, beside_stated=beside_stated)
    if read is None or is_unread_text(read):
        return False
    statement = read.statement
    unread = statement.method == READ and statement.outcome == NOT_READ
    if not unread or read.is_value or read.declares:
        return False
    found = [read_alone(one, beside_stated=beside_stated) for one in folder]
    return not tells_another_licence(statement, [r.statement for r in found if r])


class OwnNames(NamedTuple):
    """The licence files of a dependency's own licence, as it lists them: at
    the *top*, in the ``LICENSES`` *folder*, and those *past* the cap."""

    top: list[str]
    folder: list[str]
    past: PastCap | None


def _own_names(listed: Iterable[str], dist_info: str, dist_name: str) -> OwnNames:
    """Of *listed*, the paths of *dist_name*'s licence files as it lists them,
    those of its own licence: at the top, and in a ``LICENSES`` folder
    (REUSE). Any other folder is of another component. Up to the cap in all,
    those at the top first
    (:func:`~pitloom.extract._license_detect.within_files_cap`), and those
    past it; *dist_info* is the folder the warning names."""
    own = [name for name in dict.fromkeys(listed) if is_of_the_package(name)]
    top = [name for name in own if "/" not in name]
    reuse = [name for name in own if name.startswith(_REUSE)]
    names = [*top, *reuse]
    kept = within_files_cap(names, dist_info, subject="DIR", package=dist_name)
    return OwnNames(
        [n for n in top if n in kept],
        [n for n in reuse if n in kept],
        files_past_cap(names, kept),
    )


def _own_licences(
    top: Sequence[StatedLicence | None],
    folder: Sequence[StatedLicence | None],
    beside_stated: bool,
) -> tuple[tuple[StatedLicence, ...], tuple[StatedLicence, ...]]:
    """The files that state the package's own licence, of those at the *top* and in the
    ``LICENSES`` *folder* (``None``: not read): the ones at the top; with none there, or
    when each of them leads there, the ones in the folder. And the ones at the top that
    lead there. A blank file states nothing, as a project's does, and is in neither."""
    there = tuple(file for file in folder if file is not None)
    lead = bool(there) and all(_leads_to(file, there, beside_stated) for file in top)
    read = tuple(f for f in top if f is not None and _holds_text(f))
    there = tuple(file for file in there if _holds_text(file))
    return (there, read) if lead else (read, ())


def _holds_text(file: StatedLicence) -> bool:
    """Whether *file* is not blank."""
    return isinstance(file.text, str) and bool(file.text.strip())


def _each_named(classifiers: Sequence[str]) -> bool:
    """Whether *classifiers* name several licences, each an SPDX one."""
    names = licence_classifier_names(classifiers)
    read = [classify_license(name, warn=False) for name in names]
    return len(names) > 1 and all(r and r.kind not in _UNNAMED_KINDS for r in read)


def _adds_family(stated: str, classifiers: Sequence[str]) -> bool:
    """Whether one of several *classifiers* names a family of licences, and
    none that the licence *stated* does."""
    label = SourceRef(label="METADATA")
    texts = (stated, stated_licence_classifiers(classifiers))
    held = source_licences(StatedLicence(text, label) for text in texts if text)
    apart = unnamed_of(held.classifiers, held.fields)
    return len(held.classifiers) > 1 and any(statement_family(o.read) for o in apart)


def _names_all(stated: str | None, pkg_meta: CoreMetadata) -> bool:
    """Whether the Core Metadata *pkg_meta*, whose licence is *stated*, names
    each of its licences as an SPDX one, so that no file is needed to."""
    classified = classify_license(stated, warn=False)
    classifiers = pkg_meta.get_all("Classifier") or []
    if classified is not None and classified.kind not in _UNNAMED_KINDS:
        header = pkg_meta.get_all("License-Expression") or []
        reads = (classify_license(one, warn=False) for one in header)
        is_expression = any(r and r.kind not in _UNNAMED_KINDS for r in reads)
        if is_expression or not _adds_family(str(stated), classifiers):
            return True
    return _each_named(classifiers)


class DistLicences(NamedTuple):
    """The installed licence *files* that state a dependency's own licence, and every
    file *tried*, with the source outcome of each that was not read."""

    files: tuple[StatedLicence, ...] = ()
    tried: LicenceFilesTried = LicenceFilesTried()


def _states_some(stated: str | None, beside_stated: bool) -> bool:
    """Whether the licence *stated* is one a file is read beside: a text, or
    any but ``NOASSERTION`` with *beside_stated*."""
    classified = classify_license(stated, warn=False)
    kind = None if classified is None else classified.kind
    return kind == "text" or (beside_stated and kind not in (None, "noassertion"))


def _with_leading(
    tried: LicenceFilesTried, leading: Iterable[StatedLicence], is_stated: bool
) -> LicenceFilesTried:
    """*tried*, with the source outcome of each file that is no text, of those
    *leading* to the package's licence: the others stopped no conclusion."""
    reads = (read_alone(file, beside_stated=is_stated) for file in leading)
    outcomes = (file_outcome(one) for one in reads if one is not None)
    more = tuple(one for one in outcomes if one is not None)
    return tried._replace(outcomes=(*tried.outcomes, *more))


def _tried(
    names: OwnNames, files: dict[str, Any], unread: dict[str, Unread], is_open: bool
) -> LicenceFilesTried:
    """The files *names* of a dependency, each by its ``RECORD`` entry, that of
    *files*, with the source outcome of each *unread*; *is_open*: one leaves it open."""

    def path_of(name: str) -> str:
        return str(files.get(name, name))

    past = names.past and names.past.renamed(path_of)
    tried = tried_files(map(path_of, (*names.top, *names.folder)), unread, past=past)
    return tried._replace(is_open=is_open)


def _read_own(
    names: OwnNames,
    read: Callable[[str], StatedLicence | None],
    unread: dict[str, Unread],
) -> tuple[list[StatedLicence | None], list[StatedLicence | None]]:
    """What *read*, which fills *unread*, gives of the files *names* at the top and in
    the ``LICENSES`` folder; one outside at the top is as if it were not there."""
    top = [(name, read(name)) for name in names.top]
    folder = [read(name) for name in names.folder]
    outside = {_listed_as(file) for file, why in unread.items() if why == OUTSIDE}
    return [file for name, file in top if name not in outside], folder


def _opening(
    names: OwnNames,
    unread: dict[str, Unread],
    top: Sequence[StatedLicence | None],
    folder: Sequence[StatedLicence | None],
    beside_stated: bool,
) -> list[str]:
    """The files of a dependency's own licence that were not read and leave it open,
    of those *unread* (none outside) and past the cap: with one at the *top*; or in the
    ``LICENSES`` *folder*, when nothing at the top is the licence
    (:func:`_own_licences`)."""
    within = [_listed_as(file) for file, why in unread.items() if why != OUTSIDE]
    own = [one for one in within if is_of_the_package(one) and holds_the_licence(one)]
    past = () if names.past is None else names.past.names
    lost = [one for one in (*own, *past) if "/" not in one or one.startswith(_REUSE)]
    if not lost or any("/" not in name for name in lost):
        return lost  # with none lost, no text is read here
    there = [file for file in folder if file is not None]
    return lost if all(_leads_to(file, there, beside_stated) for file in top) else []


def dist_licences(
    dist_name: str,
    pkg_meta: CoreMetadata,
    stated: str | None,
    *,
    beside_stated: bool = False,
) -> DistLicences:
    """What each installed licence file of *dist_name*
    (:func:`dist_license_files`, those of its own licence) holds, when its
    Core Metadata licence *stated* names no SPDX licence (absent,
    ``UNKNOWN``/``NOASSERTION``, or text such as a classifier's own name
    ``Apache Software License``); else none, no file read.

    Not read: a file of code the package bundles (``_vendor/x/LICENSE``,
    ``LICENSE-3RD-PARTY``) or one that speaks of others (``NOTICE``). Nor any,
    beside several classifiers that each name an SPDX licence; one that names
    a family (``BSD License``) needs them. With *beside_stated*
    (``read-dependency-license-files``) the files are read whatever the
    metadata names; which of them count is the same."""
    if not beside_stated and _names_all(stated, pkg_meta):
        return DistLicences()
    try:
        dist = get_pkg_distribution(dist_name)
    except PackageNotFoundError:
        return DistLicences()
    headers = pkg_meta.get_all("License-File") or []
    # With License-File headers, the copyright reader says what is lost.
    installed, unread = installed_license_files(
        dist, headers, say_partial=None if headers else dist_name
    )
    files = {_listed_as(str(p)): p for p in installed}
    if not (files or unread):
        return DistLicences()

    def read(listed: str) -> StatedLicence | None:
        path = files.get(listed)
        if path is None:
            return None
        text = read_dist_info_file(path, dist)
        if isinstance(text, Unread):
            unread[str(path)] = text
        if not text or not isinstance(text, str):
            return None
        origin = SourceRef(label=str(path), kind=KIND_PACKAGE_FILE)
        return StatedLicence(text, origin, is_file=True, package=dist_name)

    is_stated = _states_some(stated, beside_stated)
    names = _own_names(
        headers or files,
        next(iter([*map(str, files.values()), *unread])).partition("/")[0],
        dist_name,
    )
    held = _read_own(names, read, unread)
    own, leading = _own_licences(*held, is_stated)
    opening = _opening(names, unread, *held, is_stated)
    say_shipped_pointers(unread, {str(files.get(name)) for name in opening})
    tried = _tried(names, files, unread, bool(opening))
    return DistLicences(own, _with_leading(tried, leading, is_stated))
