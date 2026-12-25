# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences of a dependency: what is declared, and what is concluded.

One metadata record (its installed Core Metadata, or its PyPI record) is
one statement, the first of its headers that names a licence; each of its
installed licence files is another. They are read by the rules of the main
package (:func:`~pitloom.extract._license_root.read_root_licences`).

See also: :mod:`pitloom.assemble.spdx3._deps_license_files` (the files) and
:mod:`pitloom.assemble.spdx3.deps_license` (what the SBOM holds).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import NamedTuple

from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import (
    LicenceFilesTried,
    StatedLicence,
    joined_licences,
)
from pitloom.extract._license_classify import is_weak_licence
from pitloom.extract._license_conclude import DEFAULT_CONVENTION, Convention
from pitloom.extract._license_root import (
    DECLARED_KEY,
    RootLicence,
    RootLicences,
    read_root_licences,
)
from pitloom.extract._license_root_read import read_alone

__all__ = ["DependencyLicence", "placeholder_of", "read_dependency_licences"]


class DependencyLicence(NamedTuple):
    """What one metadata record says of a dependency's licence: the *value*
    its cascade picks (``None`` when it states none), the provenance *entry*
    of it, and what each of its headers *stated*."""

    value: str | None
    entry: str
    stated: tuple[StatedLicence, ...] = ()


def _placeholder(value: str | None) -> bool:
    return is_weak_licence((value or "").strip())


def read_dependency_licences(
    package: str,
    metadata: DependencyLicence,
    files: Iterable[StatedLicence] = (),
    convention: Convention = DEFAULT_CONVENTION,
    *,
    hold_own_text: bool = False,
    tried: LicenceFilesTried | None = None,
) -> RootLicences:
    """The licences of the dependency *package* from its *metadata* and the
    licence *files* of its installed copy, a variant none of them states
    concluded by *convention*. A placeholder (``UNKNOWN``,
    ``NOASSERTION``) is no claim: it is in none of them
    (:func:`placeholder_of`). *hold_own_text*: another record is to be asked
    before a file's own words are the licence
    (:func:`~pitloom.extract._license_root.read_root_licences`). *tried*:
    every licence file the reader went to."""
    value = None if _placeholder(metadata.value) else metadata.value
    model = ProjectMetadata(
        name=package,
        license_name=value,
        stated_licences=joined_licences(metadata.stated, files),
        provenance={} if value is None else {DECLARED_KEY: metadata.entry},
        licence_files_tried=tried,
    )
    return read_root_licences(model, convention, hold_own_text=hold_own_text)


def placeholder_of(
    metadata: DependencyLicence, files: Iterable[StatedLicence] = ()
) -> RootLicence | None:
    """The placeholder *metadata* states, else the first a file of *files*
    is; ``None`` when none is one."""
    if metadata.value is not None and _placeholder(metadata.value):
        return RootLicence(metadata.value, metadata.entry)
    for file in files:
        if isinstance(file.text, str) and _placeholder(file.text):
            read = read_alone(file, beside_stated=False)
            return None if read is None else read.licence
    return None
