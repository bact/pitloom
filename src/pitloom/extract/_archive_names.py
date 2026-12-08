# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A wheel's or an sdist's name in its SBOM: the ``Container`` of what it
holds, for every reader of the archive (its metadata, its model scan).

The canonical file name its own metadata gives
(:mod:`pitloom.core.wheel_canonical_name`: PEP 427 for a wheel, PEP 625
for an sdist), never the file name it was given, so a renamed archive
gives the same SBOM; the kind word (``wheel``, ``sdist``) when its metadata
gives none, or a name longer than
:data:`~pitloom.core.wheel_canonical_name.MAX_WHEEL_NAME_CHARS` (said with
one ``WARNING:``). A given file name that names another archive, as the
ecosystem compares names, is said with one ``INFO:``
(:func:`~pitloom.messages.wheels.say_archive_name`).

See also: :mod:`pitloom.extract.wheel` and
:mod:`pitloom.extract.project.sdist` (the metadata readers),
:mod:`pitloom.extract.scanner_wheel` (the model scan of a wheel).
"""

from __future__ import annotations

import email
import logging
import zipfile
from typing import Any, Final

from pitloom.core.document import stated_name
from pitloom.core.wheel_canonical_name import (
    MAX_WHEEL_NAME_CHARS,
    SDIST_KIND,
    WHEEL_KIND,
    canonical_sdist_name,
    same_sdist_name,
    same_wheel_name,
    wheel_canonical_name,
)
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.wheels import (
    SDIST_NAME_CONFLICT,
    WHEEL_NAME_CONFLICT,
    say_archive_name,
)

__all__ = ["say_renamed_wheel", "sdist_container", "wheel_container"]

log = logging.getLogger(__name__)

#: :data:`~pitloom.core.wheel_canonical_name.MAX_WHEEL_NAME_CHARS` as its
#: warning names it, for each kind of archive.
_WHEEL_NAME_CAP: Final = Cap(MAX_WHEEL_NAME_CHARS, "character", "wheel-name")
_SDIST_NAME_CAP: Final = Cap(MAX_WHEEL_NAME_CHARS, "character", "sdist-name")


def _bounded(canonical: str | None, kind: str, cap: Cap, archive: str) -> str:
    """*canonical*, else *kind* for none or a name over *cap* (said)."""
    if canonical is None:
        return kind
    if len(canonical) > cap.limit:
        warn_over_cap(log, cap, archive, f"named {kind} in the SBOM")
        return kind
    return canonical


def wheel_container(
    zf: zipfile.ZipFile, members: list[tuple[str, zipfile.ZipInfo]], archive: str
) -> str:
    """The name in its SBOM of the wheel open as *zf* (its *members*, its
    file name *archive*): see the module."""
    canonical = wheel_canonical_name(zf, members, archive)
    return _bounded(canonical, WHEEL_KIND, _WHEEL_NAME_CAP, archive)


def say_renamed_wheel(given: str, container: str) -> None:
    """One ``INFO:`` when the wheel's file name *given* names another wheel
    than *container*, the name its metadata gives (none for the kind word:
    the wheel's reader says why)."""
    if container != WHEEL_KIND and not same_wheel_name(given, container):
        say_archive_name(WHEEL_NAME_CONFLICT, given, container)


def _stated(raw_pkg_info: object, pyproject: Any) -> tuple[str | None, str | None]:
    """The name and version the sdist states: its ``PKG-INFO``'s
    (*raw_pkg_info*, its bytes as read under the reader's cap; anything else
    is none), each it lacks from the ``[project]`` table of *pyproject* (the
    parsed root ``pyproject.toml``)."""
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
    """The name in its SBOM of the sdist whose ``PKG-INFO`` is
    *raw_pkg_info* and parsed root ``pyproject.toml`` *pyproject*, read in
    the order its reader reads (``PKG-INFO`` first), its file name
    *archive*: see the module."""
    canonical = canonical_sdist_name(*_stated(raw_pkg_info, pyproject))
    container = _bounded(canonical, SDIST_KIND, _SDIST_NAME_CAP, archive)
    if container != SDIST_KIND and not same_sdist_name(archive, container):
        say_archive_name(SDIST_NAME_CONFLICT, archive, container)
    return container
