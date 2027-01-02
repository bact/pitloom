# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence files of a wheel: which of its members they are, and why one
is not read.

See also: :mod:`pitloom.extract.wheel` (the caller) and
:mod:`pitloom.extract._license_file_name` (their names).
"""

from __future__ import annotations

import logging
import zipfile
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Final

from pitloom.core.lfs_pointer import parse_lfs_pointer, say_license_pointer
from pitloom.core.stated_licence import LicenceFilesTried
from pitloom.extract._license_detect import (
    LICENSE_FILE_CAP,
    LICENSE_FILE_MAX_BYTES,
    files_past_cap,
    within_files_cap,
)
from pitloom.extract._license_file_name import holds_the_licence, pick_license_names
from pitloom.extract._license_link import (
    ArchiveLinks,
    is_zip_link,
    say_unread,
    zip_links,
)
from pitloom.extract._license_outcomes import (
    POINTER,
    Unread,
    over_cap,
    tried_files,
)
from pitloom.messages.files import licence_cap_outcome, warn_archive_member_over_cap

__all__ = ["wheel_license_files"]

log = logging.getLogger(__name__)

#: The files that every ``.dist-info`` has, no licence's though one be listed.
_RECORDS: Final = frozenset({"METADATA", "WHEEL", "RECORD"})


def _base(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def _picked(
    names: Sequence[str], prefix: str, listed: Collection[str]
) -> dict[str, list[str]]:
    """The licence files among *names*, in the order they are read: basename to
    the paths that have it, ``licenses/`` first (:func:`wheel_license_files`)."""
    picked: dict[str, list[str]] = {}
    for folder in (f"{prefix}licenses/", prefix):
        # one name whatever its case is one file in the two folders, two in one
        held = {base.lower(): base for base in reversed(picked)}
        # A nested name ("vendor/LICENSE") is no licence-file name.
        here = [name[len(folder) :] for name in names if name.startswith(folder)]
        if folder == prefix:
            here = [name for name in here if name not in _RECORDS]
        for base in pick_license_names(here, listed):
            key = held.get(base.lower(), base)
            picked.setdefault(key, []).append(f"{folder}{base}")
    return picked


def wheel_license_files(
    zf: zipfile.ZipFile,
    members: Sequence[tuple[str, zipfile.ZipInfo]],
    prefix: str,
    wheel: Path,
    container: str,
    listed: Collection[str],
) -> tuple[dict[str, bytes], LicenceFilesTried]:
    """The licence files of the own ``.dist-info`` *prefix* among the
    *members* of *wheel*, open as *zf*, basename to bytes: the names
    :func:`~pitloom.extract._license_file_name.pick_license_names` picks among the
    files right in its ``licenses/`` (PEP 639), then right in it (an older
    wheel), with those *listed* by its ``METADATA`` whatever their names, a name
    in ``licenses/`` winning, up to the cap
    (:func:`~pitloom.extract._license_detect.within_files_cap`). A link is the
    file it leads to. One that is not read is left out, and said
    (:func:`_read`). Also the files tried, by their names in the wheel,
    *container* in a claim."""
    first = _picked([name for name, _ in members], prefix, listed)
    kept = within_files_cap(list(first), wheel.name, key=str(wheel))
    files = {name: info for name, info in members if not is_zip_link(info)}
    links = zip_links(zf)
    found: dict[str, bytes] = {}
    unread: dict[str, Unread] = {}
    for base in kept:
        for name in first[base]:
            data = _read(zf, files, links, name, wheel)
            if isinstance(data, bytes):
                found[_base(name)] = data
                break
            if data is not None:
                unread[name] = data
    past = files_past_cap(list(first), kept)
    if past is not None:
        past = past.renamed(lambda base: first[base][0])
    return found, tried_files((), unread, container, past=past)


def _read(
    zf: zipfile.ZipFile,
    files: Mapping[str, zipfile.ZipInfo],
    links: ArchiveLinks,
    name: str,
    wheel: Path,
) -> bytes | Unread | None:
    """The bytes of *name*, one of the *files* of *wheel* or of its *links*;
    else why not, said: a link that leads to no file, a Git LFS pointer, or a
    file over the size cap. ``None``, unsaid, for a link to a directory."""
    shown, key = f"{wheel.name}:{name}", f"{wheel}:{name}"
    is_open = holds_the_licence(name)
    try:
        file = links.follow(name, files)
    except OSError as failure:
        return say_unread(failure, shown, key, licence_open=is_open)
    if file is None:
        return None
    # Read whole above (hashed): a damaged member refused the wheel.
    with zf.open(files[file]) as fh:
        data = fh.read(LICENSE_FILE_MAX_BYTES + 1)
    if parse_lfs_pointer(data) is not None:
        say_license_pointer(shown, once=key, shipped=True, licence_open=is_open)
        return POINTER
    if len(data) > LICENSE_FILE_MAX_BYTES:
        outcome = licence_cap_outcome(is_open)
        warn_archive_member_over_cap(log, LICENSE_FILE_CAP, wheel, name, outcome)
        return over_cap(LICENSE_FILE_CAP)
    return data
