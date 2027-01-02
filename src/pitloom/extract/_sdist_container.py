# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How an sdist is named as the ``Container`` of what is read from it (its
metadata claims and licence entries), and what is said of that name: the
counterpart of :mod:`pitloom.extract._wheel_container`, under its rules.

The PEP 625 file name its own metadata gives
(:func:`~pitloom.core.wheel_canonical_name.canonical_sdist_name`: the name
and version its ``PKG-INFO`` states, each it lacks from the ``[project]``
table of its root ``pyproject.toml``, the order its reader reads them),
never the file name it was given but for its suffix (``.zip``), so an sdist
renamed before that gives the same SBOM;
:data:`~pitloom.core.wheel_canonical_name.SDIST_KIND` when its metadata
gives none, or a name longer than
:data:`~pitloom.core.wheel_canonical_name.MAX_WHEEL_NAME_CHARS` (one
``WARNING:``, the name cut). A given file name that names another sdist, as
the ecosystem compares names
(:func:`~pitloom.core.wheel_canonical_name.same_sdist_name`), is said with
one ``INFO:``. Each once per sdist and process.

See also: :mod:`pitloom.extract.project.sdist` (the caller).
"""

from __future__ import annotations

import email
import logging
from typing import Any, Final

from pitloom.core.core_metadata_text import decode_core_metadata
from pitloom.core.document import stated_name
from pitloom.core.placeholder_words import stated_version
from pitloom.core.wheel_canonical_name import (
    MAX_WHEEL_NAME_CHARS,
    SDIST_KIND,
    canonical_sdist_name,
    same_sdist_name,
)
from pitloom.messages import cut_name, emit
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.wheels import SDIST_NAME_CONFLICT

__all__ = ["sdist_container"]

log = logging.getLogger(__name__)

#: :data:`~pitloom.core.wheel_canonical_name.MAX_WHEEL_NAME_CHARS` as its
#: warning names it: the canonical name is the input.
_NAME_CAP: Final = Cap(MAX_WHEEL_NAME_CHARS, "character", "sdist-name", subject="SDIST")


def _stated(raw_pkg_info: object, pyproject: Any) -> tuple[str | None, str | None]:
    """The name and version the sdist states: its ``PKG-INFO``'s
    (*raw_pkg_info*, its bytes as read under the reader's cap; anything else
    is none), each it lacks from the ``[project]`` table of *pyproject* (the
    parsed root ``pyproject.toml``)."""
    name: str | None = None
    version: str | None = None
    if isinstance(raw_pkg_info, bytes):
        headers = email.message_from_string(decode_core_metadata(raw_pkg_info).text)
        name = stated_name(headers.get("Name"))
        version = stated_version(headers.get("Version"))
    project = pyproject.get("project") if isinstance(pyproject, dict) else None
    if isinstance(project, dict):
        if name is None:
            name = stated_name(project.get("name"))
        stated = stated_version(project.get("version"))
        if version is None and isinstance(stated, str):
            version = stated
    return name, version


def sdist_container(raw_pkg_info: object, pyproject: Any, archive: str) -> str:
    """The name in its SBOM of the sdist whose ``PKG-INFO`` is
    *raw_pkg_info* and parsed root ``pyproject.toml`` *pyproject*, its file
    name *archive*, said as the module says."""
    canonical = canonical_sdist_name(*_stated(raw_pkg_info, pyproject), archive)
    if canonical is None:
        return SDIST_KIND
    if len(canonical) > _NAME_CAP.limit:
        outcome = f"the SBOM names it {SDIST_KIND}"
        warn_over_cap(
            log, _NAME_CAP, cut_name(canonical), outcome, once=True, key=archive
        )
        return SDIST_KIND
    if not same_sdist_name(archive, canonical):
        emit(
            log,
            SDIST_NAME_CONFLICT,
            logging.INFO,
            once=f"{archive}:{canonical}",
            archive=archive,
            name=canonical,
        )
    return canonical
