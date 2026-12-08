# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An sdist's name in its SBOM: the ``Container`` of what it holds.

The PEP 625 name its own metadata gives
(:func:`~pitloom.core.wheel_canonical_name.canonical_sdist_name`), read in
the order the sdist reader reads (``PKG-INFO`` first, its root
``pyproject.toml`` filling what it lacks), never the file name as given,
so a renamed sdist gives the same SBOM; the kind word
:data:`~pitloom.core.wheel_canonical_name.SDIST_KIND` when its metadata
gives none.

See also: :mod:`pitloom.extract.project.sdist` (the caller),
:func:`pitloom.extract.wheel.wheel_container` (the same for a wheel).
"""

from __future__ import annotations

import email
from typing import Any

from pitloom.core.document import stated_name
from pitloom.core.wheel_canonical_name import SDIST_KIND, canonical_sdist_name
from pitloom.messages.wheels import SDIST_NAME_CONFLICT, say_archive_name

__all__ = ["sdist_container"]


def _stated(raw_pkg_info: object, pyproject: Any) -> tuple[str | None, str | None]:
    """The name and version the sdist states: ``PKG-INFO``'s (*raw_pkg_info*,
    its bytes; anything else is none), each it lacks from the ``[project]``
    table of *pyproject* (the parsed root ``pyproject.toml``)."""
    name: str | None = None
    version: str | None = None
    if isinstance(raw_pkg_info, bytes):
        headers = email.message_from_string(raw_pkg_info.decode("utf-8", "replace"))
        name, version = stated_name(headers.get("Name")), headers.get("Version")
    project = pyproject.get("project") if isinstance(pyproject, dict) else None
    if isinstance(project, dict):
        if name is None:
            name = stated_name(project.get("name"))
        stated = project.get("version")
        if version is None and isinstance(stated, str):
            version = stated
    return name, version


def sdist_container(raw_pkg_info: object, pyproject: Any, archive: str) -> str:
    """The sdist's name in its SBOM (see the module), from its ``PKG-INFO``
    (*raw_pkg_info*) and parsed root *pyproject*; one ``INFO:``
    (``wheel-name-conflict/sdist``) when its file name *archive* is
    another."""
    canonical = canonical_sdist_name(*_stated(raw_pkg_info, pyproject))
    if canonical is None:
        return SDIST_KIND
    if canonical != archive:
        say_archive_name(SDIST_NAME_CONFLICT, archive, canonical)
    return canonical
