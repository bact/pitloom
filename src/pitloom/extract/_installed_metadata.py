# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The installed packages whose metadata file gives nothing: missing, not
readable, not UTF-8 or without the field asked for
(:func:`unusable_metadata`).

:mod:`importlib.metadata` answers ``None`` for one, with no reason and no
public path of the ``.dist-info``, so the directories of :data:`sys.path`
are looked through as it does.

See also: :mod:`pitloom.assemble.spdx3.deps_installed` (a dependency's
version) and :mod:`pitloom.extract.env` (an environment's packages).
"""

from __future__ import annotations

import email
import os
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from packaging.utils import NormalizedName, canonicalize_name

__all__ = ["UnusableMetadata", "unusable_metadata"]

#: The metadata file of an installed package, by its directory's suffix.
_METADATA_FILES: Final = {".dist-info": "METADATA", ".egg-info": "PKG-INFO"}


@dataclass(frozen=True)
class UnusableMetadata:
    """The metadata *file* of the installed package *name* (as its
    directory spells it) that gives nothing: why, or ``None`` for a file
    read that lacks the field."""

    name: NormalizedName
    file: Path
    failure: OSError | UnicodeDecodeError | None


def unusable_metadata(
    field: str, name: str | None = None
) -> Iterator[UnusableMetadata]:
    """Each installed package (*name* only, when given) whose metadata file
    does not give *field* (``Name``, ``Version``), in the order Python finds
    them, then by name. An ``.egg-info`` that is one file is its own."""
    wanted = None if name is None else canonicalize_name(name)
    for site in dict.fromkeys(sys.path):
        for package, file in _metadata_files(Path(site)):
            if wanted is not None and package != wanted:
                continue
            failure: OSError | UnicodeDecodeError | None = None
            try:
                text = file.read_text(encoding="utf-8")
                if email.message_from_string(text).get(field):
                    continue
            except (OSError, UnicodeDecodeError) as exc:
                failure = exc
            yield UnusableMetadata(package, file, failure)


def _metadata_files(site: Path) -> list[tuple[NormalizedName, Path]]:
    """The package and the metadata file of each installed-metadata
    directory in *site*, sorted; none where it is no directory (a zip file
    on the path) or cannot be listed: Python finds no package there."""
    try:
        names = sorted(os.listdir(site))
    except OSError:
        return []
    found = []
    for entry in names:
        stem, suffix = os.path.splitext(entry)
        marker = _METADATA_FILES.get(suffix.lower())
        if marker is None:
            continue
        path = site / entry
        file = path if path.is_file() else path / marker
        found.append((canonicalize_name(stem.partition("-")[0]), file))
    return found
