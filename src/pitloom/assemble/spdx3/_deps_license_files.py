# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An installed dependency's licence files, read when its Core Metadata
names no licence.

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

from importlib.metadata import PackageNotFoundError
from importlib.metadata import distribution as get_pkg_distribution
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pitloom.core._models_wheel_types import is_dist_info_path
from pitloom.core.claim import KIND_PACKAGE_FILE, SourceRef
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._core_metadata import licence_classifier_names
from pitloom.extract._license import classify_license
from pitloom.extract._license_detect import pick_license_names
from pitloom.extract.copyright_notices import read_license_text

if TYPE_CHECKING:
    from pitloom.extract._extract_utils import CoreMetadata

#: Kinds of a Core Metadata licence that name no SPDX licence: the licence
#: files may.
_UNNAMED_KINDS = frozenset({"text", "noassertion"})


#: What the name of a file listed as a ``License-File`` starts with when it
#: speaks of others, or of no licence: setuptools lists ``NOTICE*`` and
#: ``AUTHORS*`` by default, and a notice names the licences of what a package
#: bundles.
_NOT_OF_THE_PACKAGE = (
    "AUTHORS",
    "CHANGELOG",
    "CHANGES",
    "CODE_OF_CONDUCT",
    "CONTRIBUTORS",
    "NOTICE",
    "README",
)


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


def _own_licence_files(files: list[Any]) -> list[Any]:
    """Those of *files* (:func:`dist_license_files`) that state the
    package's own licence: not a ``NOTICE``, an ``AUTHORS`` or the like, nor
    one listed in a folder (``_vendor/x/LICENSE``) beside one that is not."""
    kept = [
        (str(path).split("/", 1)[1].removeprefix("licenses/"), path)
        for path in files
        if not str(path).rsplit("/", 1)[1].upper().startswith(_NOT_OF_THE_PACKAGE)
    ]
    top = [path for listed, path in kept if "/" not in listed]
    return top or [path for _, path in kept]


def dist_licences(
    dist_name: str, pkg_meta: CoreMetadata, stated: str | None, source: str
) -> tuple[StatedLicence, ...]:
    """What each installed licence file of *dist_name*
    (:func:`dist_license_files`, those of its own licence) holds, when its
    Core Metadata licence *stated* names no SPDX licence (absent,
    ``UNKNOWN``/``NOASSERTION``, or text such as a classifier's own name
    ``Apache Software License``); else
    none, no file read. *source* is the label of the distribution's metadata
    record, which the provenance of a file names before it.

    None too when the ``License ::`` classifiers name several licences
    (python-dateutil's ``BSD License`` and ``Apache Software License``): a
    dual licence whose files LicenseID reads as one would narrow it."""
    classified = classify_license(stated, warn=False)
    if classified is not None and classified.kind not in _UNNAMED_KINDS:
        return ()
    if len(licence_classifier_names(pkg_meta.get_all("Classifier") or [])) > 1:
        return ()
    try:
        dist = get_pkg_distribution(dist_name)
    except PackageNotFoundError:
        return ()
    listed = dist_license_files(dist, pkg_meta.get_all("License-File") or [])
    return tuple(
        StatedLicence(
            text,
            SourceRef(label=str(path), kind=KIND_PACKAGE_FILE),
            is_file=True,
            package=dist_name,
            record=source,
        )
        for path in _own_licence_files(listed)
        if (text := read_dist_info_text(path, dist))
    )


__all__ = ["dist_licences", "dist_license_files", "read_dist_info_text"]
