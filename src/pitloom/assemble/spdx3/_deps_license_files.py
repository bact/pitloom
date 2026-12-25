# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An installed dependency's licence files, read when its Core Metadata
names no licence, or, with ``read-dependency-license-files``, always.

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

import os
from collections.abc import Callable, Iterable, Sequence
from importlib.metadata import PackageNotFoundError
from importlib.metadata import distribution as get_pkg_distribution
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pitloom.core._models_wheel_types import is_dist_info_path
from pitloom.core.archive_member_names import normalize_member_name
from pitloom.core.claim import KIND_PACKAGE_FILE, SourceRef
from pitloom.core.path_confine import NotOnDiskError, is_inside
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._core_metadata import (
    licence_classifier_names,
    stated_licence_classifiers,
)
from pitloom.extract._license import classify_license
from pitloom.extract._license_compare import source_licences, unnamed_of
from pitloom.extract._license_detect import within_files_cap
from pitloom.extract._license_file_name import is_of_the_package, pick_license_names
from pitloom.extract._license_link import link_failure, link_failures, say_unread
from pitloom.extract._license_relation import statement_family
from pitloom.extract._license_root_read import read_alone
from pitloom.extract._license_statement import NOT_READ, READ
from pitloom.extract._license_words import tells_another_licence
from pitloom.extract.copyright_notices import read_license_text
from pitloom.logging_config import details_wanted

if TYPE_CHECKING:
    from pitloom.extract._extract_utils import CoreMetadata

#: Kinds of a Core Metadata licence that name no SPDX licence: the licence
#: files may.
_UNNAMED_KINDS = frozenset({"text", "noassertion"})


#: The folder of a project's licence texts, by the REUSE specification.
_REUSE = "LICENSES/"


def read_dist_info_text(
    candidate: Any, dist: Any, *, say_pointer: bool = False
) -> str | None:
    """The text of the installed file *candidate* (an
    :class:`importlib.metadata.PackagePath` of the distribution *dist*)
    when it is under a ``.dist-info`` and resolves inside it, whatever its
    ``RECORD`` entry spells (``..``, a symlink out)
    (:func:`~pitloom.extract.copyright_notices.read_license_text`: capped, a
    present file that is not read, one of a ZIP archive on ``sys.path`` too,
    warned about, by its ``RECORD`` entry, a
    Git LFS pointer said with *say_pointer*); else ``None``."""
    entry = str(candidate)
    if not is_dist_info_path(entry):
        return None
    dist_info = _on_disk(dist, entry.split("/", 1)[0])
    if dist_info is None:
        say_unread(NotOnDiskError(), entry, entry)
        return None
    return read_license_text(
        Path(candidate.locate()), dist_info, shown=entry, say_pointer=say_pointer
    )


def _on_disk(dist: Any, entry: str) -> Path | None:
    """The path of the file or directory *entry* of the distribution *dist*;
    ``None`` when it is not one of the file system (a ZIP archive on
    ``sys.path``, whose paths are :class:`zipfile.Path`)."""
    found = dist.locate_file(entry)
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


def dist_license_files(dist: Any, license_files: list[str]) -> list[Any]:
    """The licence files of the installed distribution *dist*, in order and
    once each: for each of *license_files* (its ``License-File`` values),
    ``<dist-info>/licenses/<value>``, else ``<dist-info>/<value>``; with
    none, the licence files at the ``<dist-info>`` root by name
    (:func:`~pitloom.extract._license_file_name.pick_license_names`). Only
    entries of its ``RECORD`` count; ``[]`` without a ``.dist-info``. A link
    that leads to no file is said (:func:`_say_unread_links`)."""
    by_entry = {str(f): f for f in dist.files or () if is_dist_info_path(str(f))}
    tops = sorted({entry.split("/", 1)[0] for entry in by_entry})
    if not tops:
        return []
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
        return [by_entry[entry] for entry in dict.fromkeys(found)]
    # dist.files leaves such a link out from Python 3.12 on
    kept = [e for e in dict.fromkeys(found) if _failure(directory, _inner(e)) is None]
    _say_unread_links(dist, directory, license_files, [_inner(e) for e in kept])
    return [by_entry[entry] for entry in kept]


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


def _say_unread_links(
    dist: Any, directory: Path, license_files: list[str], found: Sequence[str]
) -> None:
    """The line of each licence file of *dist* that is a link to no file, in
    *directory*, its ``.dist-info``, looked for as :func:`dist_license_files`
    looked for the ones it *found*; up to the cap, with those."""
    held = set(found)
    if license_files:
        paths = [(f"licenses/{one}", one) for one in dict.fromkeys(license_files)]
        missing = [pair for pair in paths if not held.intersection(pair)]
        first = (_first_failure(directory, pair) for pair in missing)
        failures = dict(one for one in first if one is not None)
        names = list(failures)
    else:
        failures = link_failures(directory)
        names = pick_license_names(failures)
    if not names:
        return
    own = [name for name in found if is_of_the_package(name)]
    where, package = directory.name, dist.metadata["Name"]
    kept = within_files_cap(own, where, subject="DIR", package=package, links=names)
    for name in kept[len(own) :]:
        say_unread(failures[name], f"{where}/{name}", str(directory / name))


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
    if read is None:
        return False
    statement = read.statement
    unread = statement.method == READ and statement.outcome == NOT_READ
    if not unread or read.is_value or read.declares:
        return False
    found = [read_alone(one, beside_stated=beside_stated) for one in folder]
    return not tells_another_licence(statement, [r.statement for r in found if r])


def _own_names(
    listed: Iterable[str], dist_info: str, dist_name: str
) -> tuple[list[str], list[str]]:
    """Of *listed*, the paths of *dist_name*'s licence files as it lists them,
    those of its own licence: at the top, and in a ``LICENSES`` folder
    (REUSE). Any other folder is of another component. Up to the cap in all,
    those at the top first
    (:func:`~pitloom.extract._license_detect.within_files_cap`); *dist_info*
    is the folder the warning names."""
    own = [name for name in dict.fromkeys(listed) if is_of_the_package(name)]
    top = [name for name in own if "/" not in name]
    reuse = [name for name in own if name.startswith(_REUSE)]
    kept = within_files_cap([*top, *reuse], dist_info, subject="DIR", package=dist_name)
    return [n for n in top if n in kept], [n for n in reuse if n in kept]


def _own_licences(
    names: tuple[Sequence[str], Sequence[str]],
    read: Callable[[str], StatedLicence | None],
    beside_stated: bool,
) -> tuple[StatedLicence, ...]:
    """The files that state the package's own licence, of *names*
    (:func:`_own_names`: at the top, in ``LICENSES``), each as *read* gives it
    (``None``: not read): the ones at the top; with none there, or when each
    of them leads there, the ones in the folder. A blank file states nothing,
    as a project's does."""
    top, folder = ([read(name) for name in group] for group in names)
    there = tuple(file for file in folder if file is not None)
    if there and all(_leads_to(file, there, beside_stated) for file in top):
        return tuple(file for file in there if _holds_text(file))
    return tuple(file for file in top if file is not None and _holds_text(file))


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


def dist_licences(
    dist_name: str,
    pkg_meta: CoreMetadata,
    stated: str | None,
    source: str,
    *,
    beside_stated: bool = False,
) -> tuple[StatedLicence, ...]:
    """What each installed licence file of *dist_name*
    (:func:`dist_license_files`, those of its own licence) holds, when its
    Core Metadata licence *stated* names no SPDX licence (absent,
    ``UNKNOWN``/``NOASSERTION``, or text such as a classifier's own name
    ``Apache Software License``); else
    none, no file read. *source* is the label of the distribution's metadata
    record, which the provenance of a file names before it.

    Not read: a file of code the package bundles (``_vendor/x/LICENSE``,
    ``LICENSE-3RD-PARTY``) or one that speaks of others (``NOTICE``). Nor any,
    beside several classifiers that each name an SPDX licence; one that names
    a family (``BSD License``) needs them. With *beside_stated*
    (``read-dependency-license-files``) the files are read whatever the
    metadata names; which of them count is the same."""
    if not beside_stated and _names_all(stated, pkg_meta):
        return ()
    try:
        dist = get_pkg_distribution(dist_name)
    except PackageNotFoundError:
        return ()
    headers = pkg_meta.get_all("License-File") or []
    files = {_listed_as(str(p)): p for p in dist_license_files(dist, headers)}
    if not files:
        return ()

    def read(listed: str) -> StatedLicence | None:
        path = files.get(listed)
        if path is None:
            return None
        text = read_dist_info_text(path, dist, say_pointer=details_wanted())
        if not text:
            return None
        origin = SourceRef(label=str(path), kind=KIND_PACKAGE_FILE)
        return StatedLicence(
            text, origin, is_file=True, package=dist_name, record=source
        )

    classified = classify_license(stated, warn=False)
    kind = None if classified is None else classified.kind
    is_stated = kind == "text" or (beside_stated and kind not in (None, "noassertion"))
    dist_info = str(next(iter(files.values()))).partition("/")[0]
    names = _own_names(headers or files, dist_info, dist_name)
    return _own_licences(names, read, is_stated)


__all__ = ["dist_licences", "dist_license_files", "read_dist_info_text"]
