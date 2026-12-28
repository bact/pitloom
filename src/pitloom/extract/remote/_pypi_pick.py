# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The file of a PyPI release to download, and what is said when the release
has none of the kind asked for.

See also: :mod:`pitloom.extract.remote.pypi_select` (the choice) and
:mod:`pitloom.extract.remote.pypi` (the download).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from pitloom.extract.remote import pypi_url
from pitloom.extract.remote._http_fetch import remote_error, shown_url, url_refusal
from pitloom.extract.remote._pypi_release import Release
from pitloom.extract.remote.pypi_select import (
    SDIST,
    WHEEL,
    ReleaseFile,
    pick_sdist,
    pick_wheel,
)
from pitloom.extract.remote.pypi_url import PypiTarget
from pitloom.logging_config import loggable
from pitloom.messages.network import FILE_HOST_REFUSED_LINE, URL_REFUSED
from pitloom.messages.pypi import (
    NO_COMPATIBLE_FILE_LINE,
    NO_COMPATIBLE_WHEEL_LINES,
    NO_DIGEST_LINE,
    NO_FILE_LINE,
    NO_SDIST_LINES,
    NO_SDIST_OR_WHEEL_LINE,
    NO_WHEEL_LINES,
    PYPI_RESPONSE_INVALID,
    RELEASE_FILE_NOT_FOUND,
    RELEASE_FILE_NOT_FOUND_COMPATIBLE,
    RELEASE_FILE_NOT_FOUND_SDIST,
)

__all__ = ["Pick", "checked_file", "has_readable", "pick_file"]

#: How many wheel file names a refusal lists before "and N more".
_NAMES_SHOWN: Final = 10


@dataclass(frozen=True)
class Pick:
    """The file picked and how many of its kind were candidates."""

    file: ReleaseFile
    candidates: int


def _names(files: Sequence[ReleaseFile]) -> str:
    """The file names of *files*, comma-separated, ``and N more`` after
    :data:`_NAMES_SHOWN`."""
    shown = ", ".join(f.filename for f in files[:_NAMES_SHOWN])
    more = len(files) - _NAMES_SHOWN
    return shown + (f" and {more} more" if more > 0 else "")


def _candidate(files: Sequence[ReleaseFile], kind: str) -> Pick | None:
    """The file of *kind* a command that reads it would pick, or ``None``."""
    if kind == SDIST:
        sdist = pick_sdist(files)
        return None if sdist is None else Pick(sdist.file, sdist.count)
    wheel = pick_wheel(files)
    return None if wheel is None else Pick(wheel.file, wheel.compatible)


def has_readable(files: Sequence[ReleaseFile], kind: str) -> bool:
    """Whether a command that reads the *kind* file finds one it would
    download: a pick with a digest, on a host of PyPI's files."""
    pick = _candidate(files, kind)
    return (
        pick is not None
        and pick.file.sha256 is not None
        and url_refusal(pick.file.url, pypi_url.FILE_HOSTS) is None
    )


def pick_file(
    target: PypiTarget, release: Release, files: list[ReleaseFile], kind: str
) -> Pick:
    """The file of *kind* to read.

    Raises:
        RemoteSourceError: ``pypi.no-wheel``, ``pypi.no-compatible-wheel``
            or ``pypi.no-sdist``. It names what reads the other kind only
            when the release has a file of it to read.
    """
    pick = _candidate(files, kind)
    if pick is not None:
        return pick
    wheels = [f for f in files if f.kind == WHEEL]
    values = {"name": target.canonical, "version": loggable(release.version)}
    other = has_readable(files, WHEEL if kind == SDIST else SDIST)
    if other:
        values["url"] = target.project_url
    if kind == SDIST:
        raise remote_error(
            "pypi.no-sdist",
            RELEASE_FILE_NOT_FOUND_SDIST,
            NO_SDIST_LINES if other else NO_SDIST_OR_WHEEL_LINE,
            **values,
        )
    if wheels:
        raise remote_error(
            "pypi.no-compatible-wheel",
            RELEASE_FILE_NOT_FOUND_COMPATIBLE,
            NO_COMPATIBLE_WHEEL_LINES if other else NO_COMPATIBLE_FILE_LINE,
            files=_names(wheels),
            **values,
        )
    raise remote_error(
        "pypi.no-wheel",
        RELEASE_FILE_NOT_FOUND,
        NO_WHEEL_LINES if other else NO_FILE_LINE,
        **values,
    )


def checked_file(pick: Pick) -> str:
    """The SHA-256 PyPI declares for the picked file, once its digest and
    host are checked.

    Raises:
        RemoteSourceError: ``pypi.response-invalid`` (no digest) or
            ``pypi.url-refused`` (a download URL on another host).
    """
    file = pick.file
    if file.sha256 is None:
        raise remote_error(
            "pypi.response-invalid",
            PYPI_RESPONSE_INVALID,
            NO_DIGEST_LINE,
            file=loggable(file.filename),
        )
    hosts = pypi_url.FILE_HOSTS
    if url_refusal(file.url, hosts) is not None:
        raise remote_error(
            "pypi.url-refused",
            URL_REFUSED,
            FILE_HOST_REFUSED_LINE,
            file=loggable(file.filename),
            target=shown_url(file.url),
            hosts=", ".join(sorted(hosts)),
        )
    return file.sha256
