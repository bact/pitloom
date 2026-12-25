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

import re
from collections.abc import Callable, Sequence
from importlib.metadata import PackageNotFoundError
from importlib.metadata import distribution as get_pkg_distribution
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pitloom.core._models_wheel_types import is_dist_info_path
from pitloom.core.claim import KIND_PACKAGE_FILE, SourceRef
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._core_metadata import (
    licence_classifier_names,
    stated_licence_classifiers,
)
from pitloom.extract._license import classify_license
from pitloom.extract._license_compare import source_licences, unnamed_of
from pitloom.extract._license_detect import pick_license_names
from pitloom.extract._license_relation import statement_family
from pitloom.extract._license_root_read import read_alone
from pitloom.extract._license_statement import NOT_READ, READ
from pitloom.extract._license_words import tells_another_licence
from pitloom.extract.copyright_notices import read_license_text

if TYPE_CHECKING:
    from pitloom.extract._extract_utils import CoreMetadata

#: Kinds of a Core Metadata licence that name no SPDX licence: the licence
#: files may.
_UNNAMED_KINDS = frozenset({"text", "noassertion"})


#: What the name of a listed file starts with when it speaks of others, or
#: of no licence: setuptools lists ``NOTICE*`` and ``AUTHORS*`` by default.
_SPEAKS_OF_OTHERS = (
    "ACKNOWLEDG",
    "AUTHORS",
    "CHANGELOG",
    "CHANGES",
    "CODE_OF_CONDUCT",
    "CONTRIBUTORS",
    "CREDITS",
    "NOTICE",
    "OPEN_SOURCE",
    "README",
    "THANKS",
)
#: A path of the licence of code a package bundles.
_BUNDLED = re.compile(
    r"(?<![a-z])((vendor(s|ed)?|bundled|dependenc(y|ies))(?![a-z])"
    r"|(third|3rd)[-_ .]?part(y|ies))",
    re.IGNORECASE,
)
#: The folder of a project's licence texts, by the REUSE specification.
_REUSE = "LICENSES/"


def read_dist_info_text(candidate: Any, dist: Any) -> str | None:
    """The text of the installed file *candidate* (an
    :class:`importlib.metadata.PackagePath` of the distribution *dist*)
    when it is under a ``.dist-info`` and resolves inside it, whatever its
    ``RECORD`` entry spells (``..``, a symlink out)
    (:func:`~pitloom.extract.copyright_notices.read_license_text`: capped, a
    present file that is not read warned about, by its ``RECORD`` entry);
    else ``None``."""
    entry = str(candidate)
    if not is_dist_info_path(entry):
        return None
    dist_info = Path(dist.locate_file(entry.split("/", 1)[0]))
    return read_license_text(Path(candidate.locate()), dist_info, shown=entry)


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
    (:func:`~pitloom.extract._license_detect.pick_license_names`). Only
    entries of its ``RECORD`` count; ``[]`` without a ``.dist-info``."""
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
    return [by_entry[entry] for entry in dict.fromkeys(found)]


def _listed_as(entry: str) -> str:
    """The path of the ``RECORD`` *entry* of a licence file as the package
    lists it."""
    return entry.split("/", 1)[1].removeprefix("licenses/")


def _is_of_the_package(listed: str) -> bool:
    """Whether the name of a file, as the package lists it, lets it be the
    package's own licence, not one of code it bundles nor a file that speaks
    of others."""
    name = listed.rsplit("/", 1)[-1].upper()
    return not (name.startswith(_SPEAKS_OF_OTHERS) or _BUNDLED.search(listed))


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


def _own_licences(
    listed: Sequence[str],
    read: Callable[[str], StatedLicence | None],
    beside_stated: bool,
) -> tuple[StatedLicence, ...]:
    """The files that state the package's own licence, of those *listed*
    (their paths as the package lists them), each as *read* gives it
    (``None``: not read): the ones at the top; with none there, or when each
    of them leads there, the ones in a ``LICENSES`` folder (REUSE). Any other
    folder is of another component."""
    own = [name for name in listed if _is_of_the_package(name)]
    top = [read(name) for name in own if "/" not in name]
    at_top = tuple(file for file in top if file is not None)
    # read only where it decides: a reading is said once
    reuse = [name for name in own if name.startswith(_REUSE)]
    folder = tuple(file for name in reuse if (file := read(name)) is not None)
    if folder and all(_leads_to(file, folder, beside_stated) for file in top):
        return folder
    return at_top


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

    def read(listed: str) -> StatedLicence | None:
        path = files.get(listed)
        text = None if path is None else read_dist_info_text(path, dist)
        if not text:
            return None
        origin = SourceRef(label=str(path), kind=KIND_PACKAGE_FILE)
        return StatedLicence(
            text, origin, is_file=True, package=dist_name, record=source
        )

    classified = classify_license(stated, warn=False)
    kind = None if classified is None else classified.kind
    is_stated = kind == "text" or (beside_stated and kind not in (None, "noassertion"))
    return _own_licences(list(dict.fromkeys(headers or files)), read, is_stated)


__all__ = ["dist_licences", "dist_license_files", "read_dist_info_text"]
