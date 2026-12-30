# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An installed ``.dist-info`` or ``.egg-info`` folder that is named for one
package while its metadata states the name of another (``other-1.0.dist-info``
with ``Name: notother``). Which of the two is installed is not known (ruled
2026-12-30: neither name is chosen).

``pip`` and ``uv`` refuse a wheel that would leave one; ``python -m installer``
does not (tried 2026-12-30 with pip 26.3.1 and uv 0.11.32).

See also: :mod:`pitloom.assemble.spdx3._dep_misnamed` (a project's dependency),
:mod:`pitloom.core.installed_packages` (the lookup that passes such a folder over).
"""

from __future__ import annotations

import codecs
import email
import logging
import os
from collections.abc import Iterable
from pathlib import Path
from typing import Final, NamedTuple

from packaging.utils import canonicalize_name
from packaging.version import Version

from pitloom.core.installed_folders import (
    entry_of,
    files_named,
    folder_version,
    metadata_files,
    of_folder,
)
from pitloom.core.installed_packages import is_other_name
from pitloom.core.pep440 import parse_version
from pitloom.extract.installed_headers import HeaderProblem, header_block, stated_name
from pitloom.messages.metadata import METADATA_OVER_CAP, warn_misnamed_listed

__all__ = ["Misnamed", "misnamed_at", "misnamed_in", "place_of", "say_misnamed"]

log = logging.getLogger(__name__)

#: The metadata file in an ``.egg`` directory.
_EGG_FILE: Final = "EGG-INFO/PKG-INFO"


class Misnamed(NamedTuple):
    """One such folder: its path, the metadata file in it (``""`` for an entry
    that is one file), and the name and version each of the two gives; ``None``
    for a version that is not there."""

    path: str
    file: str
    named: str
    named_version: str | None
    stated: str
    stated_version: str | None
    #: Whether its versions were read: not of one in no directory.
    is_read: bool = True
    #: Why the metadata's version is not known, though it may state one.
    unread: str = ""

    @property
    def entry(self) -> str:
        """The name of the folder."""
        return os.path.basename(self.path)

    @property
    def label(self) -> str:
        """The metadata file as provenance names it."""
        return f"{self.entry}/{self.file}" if self.file else self.entry

    @property
    def names(self) -> frozenset[str]:
        """The two names, in PEP 503 form."""
        return frozenset(map(canonicalize_name, (self.named, self.stated)))

    @property
    def version(self) -> Version | None:
        """The version both give, compared as PEP 440 versions; ``None`` when
        they differ, or one is missing or no version."""
        named, stated = self.releases
        return named if named == stated else None

    @property
    def releases(self) -> tuple[Version | None, Version | None]:
        """The two versions; an install writes the ``-`` of one (``1.0-1``) and
        the ``!`` (``1!2.0``) as ``_`` in the folder's name."""
        spelt = self.named_version or ""
        named = parse_version(spelt.replace("_", "-"))
        return (
            named or parse_version(spelt.replace("_", "!", 1)),
            parse_version(self.stated_version),
        )

    def _release(self, name: str, version: str | None) -> str:
        if not self.is_read:
            return name
        return f"{name} {version}" if version else f"{name} (no version)"

    @property
    def _stated_release(self) -> str:
        if self.unread and not self.stated_version:
            return f"{self.stated} (version not read: {self.unread})"
        return self._release(self.stated, self.stated_version)

    @property
    def in_folder(self) -> str:
        """What the name of the folder says, for a message."""
        return self._release(self.named, self.named_version)

    @property
    def in_metadata(self) -> str:
        """What the metadata says, for a message."""
        return self._stated_release


def place_of(path: str) -> str:
    """What tells whether two paths are of one folder."""
    return os.path.normcase(os.path.realpath(path))


def _bare(block: bytes) -> bytes:
    """*block* without the byte-order mark an editor put first, which hides the
    header behind it."""
    return block.removeprefix(codecs.BOM_UTF8)


def _misnamed(path: Path, *, listed: bool) -> Misnamed | None:
    """The folder of the metadata file *path* when it is one, read by the
    headers up to their cap. *listed*: as ``pipdeptree`` reads the name, to which
    one behind a byte-order mark is none."""
    block, problem = header_block(path)
    stated, named = stated_name(block if listed else _bare(block)), of_folder(path)
    # Python takes the name up to the first hyphen, whatever follows it.
    first = entry_of(path).name.rpartition(".")[0].partition("-")[0]
    if not is_other_name(stated, named) or not is_other_name(stated, first):
        return None
    return _read(path, stated, block, problem)


def _read(
    path: Path, stated: str, block: bytes, problem: HeaderProblem | None
) -> Misnamed:
    """The folder of the metadata file *path*, with the header *block* of it."""
    entry = entry_of(path)
    file = "" if entry == path else path.name
    found = Misnamed(
        str(entry), file, of_folder(path), folder_version(path), stated, None
    )
    return _with_version(found, block, problem)


def _with_version(
    found: Misnamed, block: bytes, problem: HeaderProblem | None
) -> Misnamed:
    """*found* with the version in the header *block* of its metadata file."""
    headers = email.message_from_bytes(_bare(block))
    over_cap = problem is not None and problem.why == METADATA_OVER_CAP
    return found._replace(
        stated_version=str(headers.get("Version", "")).strip() or None,
        unread=problem.note if problem is not None and over_cap else "",
    )


def misnamed_at(path: str, name: str, stated: str) -> Misnamed | None:
    """The one at *path*, found by *name*, whose metadata states *stated*
    (:func:`~pitloom.core.installed_packages.misnamed_folders`, which reads a
    name with a control character too). Not read when it is in no directory (a ZIP
    archive, a finder of its own). ``None`` for any other directory but an
    ``.egg``: Python takes ``acme-kit-1.0.dist-info`` for one of ``acme``, which
    neither name is."""
    files = files_named(os.path.dirname(path) or os.curdir, name)
    file = next((one for one in files if str(entry_of(one)) == path), None)
    if file is not None:
        return _read(file, stated, *header_block(file))
    if not os.path.isdir(path):
        return Misnamed(path, "", name, None, stated, None, is_read=False)
    if not path.lower().endswith(".egg"):
        return None
    # Named as an install names its .egg-info: other-1.0-py3.8.
    named = _read(Path(path).with_suffix(".egg-info"), stated, b"", None)
    inside = Path(path, _EGG_FILE)
    return _with_version(
        named._replace(path=path, file=_EGG_FILE), *header_block(inside)
    )


def misnamed_in(folders: Iterable[str]) -> list[Misnamed]:
    """Each such folder in the directories *folders*, by path. A package in a
    ZIP archive or an ``.egg`` directory is not looked at."""
    return _sorted(_misnamed(path, listed=False) for path in metadata_files(folders))


def _sorted(found: Iterable[Misnamed | None]) -> list[Misnamed]:
    return sorted(filter(None, found), key=lambda one: one.path)


def say_misnamed(folders: Iterable[str]) -> None:
    """One ``WARNING:`` for each such folder in *folders*, the search path of the
    environment ``loom env`` describes: ``pipdeptree`` lists it by the name and
    version its metadata states."""
    for one in _sorted(
        _misnamed(path, listed=True) for path in metadata_files(folders)
    ):
        warn_misnamed_listed(
            log, folder=one.path, in_folder=one.in_folder, in_metadata=one.in_metadata
        )
