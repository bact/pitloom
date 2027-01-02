# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Archive member names -> install-location names, identical on every OS.

Every reader that turns wheel or sdist archive members into
``ProjectFile``/``IncludedFile`` distribution paths goes through
:func:`file_members` (:func:`zip_file_members` for a ZIP), so
``software_File.name`` and every lookup keyed by it (``contains``,
``hasDataFile``, registry, phantom dependencies) agree.

See also: ``working-docs/implementation/archive-member-names.md``.
"""

from __future__ import annotations

import logging
import re
import zipfile
from collections import Counter
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Final, Literal, NamedTuple, TypeVar

from pitloom.core._models_wheel_types import to_posix_distribution_path
from pitloom.messages.files import Cap
from pitloom.messages.wheels import (
    MEMBER_DIRECTORY_DATA,
    MEMBER_NORMALISED,
    MEMBER_OVERWRITTEN,
    MEMBER_SHADOWED,
    MEMBER_UNSAFE,
    NAMED_MEMBERS,
    refuse_archive_over_cap,
    warn_archive_member,
    warn_more_members,
)

if TYPE_CHECKING:
    from pitloom.messages import Frame

MemberNameStatus = Literal["ok", "normalized", "unsafe"]

T = TypeVar("T")

#: Most characters of a member's name: Linux's own limit on a path, the
#: largest of any system.
MAX_NAME_CHARS: Final = 4096
#: Most members of an archive, its directories and links too, and most bytes
#: they unpack to: three and four times the most found on PyPI (62,778 of the
#: sdist of ``homeassistant``, 2.08 GB of a wheel of ``tensorflow``).
MAX_MEMBERS: Final = 200_000
MAX_UNPACKED_BYTES: Final = 8 * 1024**3
#: Most bytes of a ZIP's index, which is loaded whole: over 300 for each of
#: :data:`MAX_MEMBERS`, whose entries take about 120 each, and eleven times the
#: most found on PyPI (5.9 MB for the 59,915 members of a wheel of
#: ``homeassistant``). Checked by :class:`~pitloom.core.archive_zip.ArchiveZipFile`.
MAX_INDEX_BYTES: Final = 64 * 1024**2
#: Most directories the names of an archive need, and most characters of
#: their names in all: at least five times the most found on PyPI (17,310 and
#: 1,995,008, both of ``msgraph-beta-sdk``).
MAX_DIRECTORIES: Final = 110_000
MAX_DIRECTORY_CHARS: Final = 10_000_000

_DRIVE_PREFIX = re.compile(r"^[A-Za-z]:")


class MemberName(NamedTuple):
    """A classified archive member name.

    ``name`` is the install location (``/``-separated, no empty or ``.``
    segments) when ``status`` is ``"ok"`` or ``"normalized"``. For
    ``"unsafe"`` it is the ``/``-separated raw name, for messages only --
    never use it as a path.
    """

    name: str
    status: MemberNameStatus


def normalize_member_name(raw: str) -> MemberName:
    """Classify and normalise one raw archive member name.

    Separators become ``/`` (the Windows reading, so one archive gives one
    name on every OS); empty and ``.`` segments are dropped. A name that is
    absolute (leading ``/``, or a first remaining segment starting with a
    drive such as ``C:`` -- ``a:b.py`` included, drive-relative on
    Windows), has a ``..`` segment, contains NUL or is empty after
    normalisation has no install location and is ``"unsafe"`` -- it is not
    rewritten into a legal-looking path.
    """
    posix = to_posix_distribution_path(raw)
    segments = [s for s in posix.split("/") if s not in ("", ".")]
    if (
        not segments
        or posix.startswith("/")
        or _DRIVE_PREFIX.match(segments[0])
        or "\0" in posix
        or ".." in segments
    ):
        return MemberName(posix, "unsafe")
    name = "/".join(segments)
    return MemberName(name, "ok" if name == raw else "normalized")


def _classify(raw: str, dot_prefix_ok: bool) -> MemberName:
    member = normalize_member_name(raw)
    if dot_prefix_ok and raw.startswith("./") and member.name == raw[2:]:
        return MemberName(member.name, "ok")
    return member


def checked_name(raw: str, archive_name: str) -> str:
    """*raw*, a member's name or a link's target.

    Raises:
        pitloom.messages.CodedValueError: It is over :data:`MAX_NAME_CHARS`
            (``over-cap``).
    """
    if len(raw) > MAX_NAME_CHARS:
        cap = Cap(MAX_NAME_CHARS, "character", "archive-member-name")
        raise refuse_archive_over_cap(archive_name, cap)
    return raw


def check_size(members: int, unpacked: int, archive_name: str) -> None:
    """Refuse an archive of *members* members that unpack to *unpacked* bytes,
    or that has as many so far, past a cap.

    Raises:
        pitloom.messages.CodedValueError: It is over :data:`MAX_MEMBERS` or
            :data:`MAX_UNPACKED_BYTES` (``over-cap``).
    """
    if members > MAX_MEMBERS:
        cap = Cap(MAX_MEMBERS, "member", "archive-members")
        raise refuse_archive_over_cap(archive_name, cap)
    if unpacked > MAX_UNPACKED_BYTES:
        cap = Cap(MAX_UNPACKED_BYTES, "byte", "archive-unpacked-size")
        raise refuse_archive_over_cap(archive_name, cap)


def check_index(size: int, archive_name: str) -> None:
    """Refuse a ZIP whose index takes *size* bytes, past the cap.

    Raises:
        pitloom.messages.CodedValueError: It is over :data:`MAX_INDEX_BYTES`
            (``over-cap``).
    """
    if size > MAX_INDEX_BYTES:
        cap = Cap(MAX_INDEX_BYTES, "byte", "archive-index")
        raise refuse_archive_over_cap(archive_name, cap)


def zip_infos(zf: zipfile.ZipFile, archive_name: str) -> list[zipfile.ZipInfo]:
    """The entries of a ZIP (wheel or ``.zip`` sdist), whose sizes are those
    its index states: no more of a member is read
    (:class:`~pitloom.core.bounded_zip.BoundedZipFile`).

    Raises:
        pitloom.messages.CodedValueError: They are over a cap
            (:func:`check_size`).
    """
    infos = zf.infolist()
    check_size(len(infos), sum(info.file_size for info in infos), archive_name)
    return infos


def checked_directories(names: Iterable[str], archive_name: str) -> set[str]:
    """Every parent directory of *names*, which the SBOM lists each by its
    whole name.

    Raises:
        pitloom.messages.CodedValueError: They, or their names, are over
            their cap (``over-cap``).
    """
    found: set[str] = set()
    characters = 0
    for name in names:
        end = name.rfind("/")
        # A known directory's own parents are known too.
        while end >= 0 and name[:end] not in found:
            found.add(name[:end])
            characters += end
            end = name.rfind("/", 0, end)
        if len(found) > MAX_DIRECTORIES:
            cap = Cap(MAX_DIRECTORIES, "directory", "archive-directories")
            raise refuse_archive_over_cap(archive_name, cap)
        if characters > MAX_DIRECTORY_CHARS:
            cap = Cap(MAX_DIRECTORY_CHARS, "character", "archive-directory-names")
            raise refuse_archive_over_cap(archive_name, cap)
    return found


class _Said:
    """The ``WARNING:`` lines of one listing of an archive: per kind, one for
    each of the first :data:`~pitloom.messages.wheels.NAMED_MEMBERS` members,
    and one that counts the rest (:meth:`rest`); none without a *logger*."""

    def __init__(
        self, logger: logging.Logger | None, archive_name: str, frame: Frame | None
    ) -> None:
        self._logger = logger
        self._archive_name = archive_name
        self._frame = frame
        self._counts: Counter[str] = Counter()

    def member(self, kind: str, raw: str, other: str | None = None) -> None:
        """Say or count the member *raw* of *kind*; *other* is the raw name
        of the one that overwrites it, or its own install name, where *kind*
        has one."""
        self._counts[kind] += 1
        if self._logger is None or self._counts[kind] > NAMED_MEMBERS:
            return
        warn_archive_member(
            self._logger,
            kind,
            self._archive_name,
            raw,
            frame=self._frame,
            later=other if kind == MEMBER_OVERWRITTEN else None,
            listed_as=other if kind == MEMBER_NORMALISED else None,
        )

    def rest(self) -> None:
        """Say how many of each kind were not named, in the order met."""
        for kind, count in self._counts.items():
            if self._logger is not None and count > NAMED_MEMBERS:
                more = count - NAMED_MEMBERS
                frame = self._frame
                warn_more_members(
                    self._logger, kind, self._archive_name, more, frame=frame
                )


def _refuse_duplicate(
    classified: list[tuple[str, MemberName, T]],
    last: dict[str, int],
    on_duplicate: Callable[[str, str], Exception],
) -> None:
    """Raise what *on_duplicate* returns for the first member of *classified*
    that a later one repeats, *last* being the last index of each name."""
    for index, (raw, member, _) in enumerate(classified):
        if member.status != "unsafe" and last[member.name] != index:
            later = classified[last[member.name]][0]
            raise on_duplicate(raw, later)


def archive_members(
    entries: Iterable[tuple[str, T]],
    archive_name: str,
    logger: logging.Logger | None,
    frame: Frame | None = None,
    *,
    dot_prefix_ok: bool = False,
    on_duplicate: Callable[[str, str], Exception] | None = None,
) -> list[tuple[str, T]]:
    """*entries* (raw member name, payload) as (install-location name,
    payload), in archive order.

    One ``WARNING:`` for each of the first members of a kind, quoting its raw
    name, and one for the rest, counted (:class:`_Said`; *frame* is
    :data:`~pitloom.messages.BUILD_FRAME` on the ``--allow-build`` route,
    whose lines say ``not copied`` where a read says ``not listed``), that is:

    - left out as unsafe (see :func:`normalize_member_name`);
    - left out because a later member has the same normalised name: read
      with ``\\`` as a separator, as on Windows, an installer extracting
      in archive order leaves the later one behind (on POSIX, pip keeps a
      backslash name as a separate literal file; exact and ``./``
      duplicates overwrite there too);
    - left out because it is a file whose name is also a directory of other
      members (no installer can write both);
    - kept under its normalised name.

    *logger* ``None`` logs nothing, for a second read of an archive
    another call already reported on. *dot_prefix_ok* treats one leading
    ``./`` as conforming (ordinary for tar, not for a wheel's ZIP), so it
    alone does not warn. *on_duplicate* turns the second case into a refusal:
    called with the raw name of the first member whose normalised name a
    later one repeats and that of the last such one, it returns the
    exception to raise, before anything is logged.

    Raises:
        pitloom.messages.CodedValueError: A name, the directories they need,
            or the names of those are over their cap (``over-cap``).
    """
    classified = [
        (checked_name(raw, archive_name), _classify(raw, dot_prefix_ok), payload)
        for raw, payload in entries
    ]
    last = {m.name: i for i, (_, m, _) in enumerate(classified) if m.status != "unsafe"}
    if on_duplicate is not None:
        _refuse_duplicate(classified, last, on_duplicate)
    directories = checked_directories(last, archive_name)
    members: list[tuple[str, T]] = []
    said = _Said(logger, archive_name, frame)
    for index, (raw, member, payload) in enumerate(classified):
        other: str | None = None
        if member.status == "unsafe":
            kind = MEMBER_UNSAFE
        elif last[member.name] != index:
            kind, other = MEMBER_OVERWRITTEN, classified[last[member.name]][0]
        elif member.name in directories:
            kind = MEMBER_SHADOWED
        else:
            members.append((member.name, payload))
            if member.status == "ok":
                continue
            kind, other = MEMBER_NORMALISED, member.name
        said.member(kind, raw, other)
    said.rest()
    return members


def is_directory_name(raw: str) -> bool:
    """Whether the raw member name *raw* names a directory: it ends in
    ``/``, ``\\`` or a ``.`` segment (``pkg/.``). Judged from the raw name,
    not ``ZipInfo.is_dir()`` (reads ``filename``, converted from ``os.sep``
    only on Windows) or ``TarInfo.isdir()`` (a regular file named ``pkg\\``
    stays a file), so a ZIP and a tar agree on every OS.
    """
    posix = to_posix_distribution_path(raw)
    return posix.endswith(("/", "/.")) or posix == "."


def file_members(
    entries: Iterable[tuple[str, int, T]],
    archive_name: str,
    logger: logging.Logger | None,
    frame: Frame | None = None,
    *,
    dot_prefix_ok: bool = False,
    on_duplicate: Callable[[str, str], Exception] | None = None,
) -> list[tuple[str, T]]:
    """:func:`archive_members` over an archive's file-typed entries
    (raw name, size, payload), after dropping the ones whose name is a
    directory (:func:`is_directory_name`); one that carries data gets a
    ``WARNING:`` too, since its bytes are dropped."""
    files: list[tuple[str, T]] = []
    said = _Said(logger, archive_name, frame)
    for raw, size, payload in entries:
        if not is_directory_name(raw):
            files.append((raw, payload))
        elif size:
            said.member(MEMBER_DIRECTORY_DATA, raw)
    said.rest()
    return archive_members(
        files,
        archive_name,
        logger,
        frame,
        dot_prefix_ok=dot_prefix_ok,
        on_duplicate=on_duplicate,
    )


def zip_file_members(
    zf: zipfile.ZipFile,
    archive_name: str,
    logger: logging.Logger | None,
    frame: Frame | None = None,
    *,
    on_duplicate: Callable[[str, str], Exception] | None = None,
) -> list[tuple[str, zipfile.ZipInfo]]:
    """:func:`file_members` for a ZIP (wheel or ``.zip`` sdist). Names come
    from ``orig_filename``, so the result does not depend on the OS.

    Raises:
        pitloom.messages.CodedValueError: It is over a cap (``over-cap``:
            :func:`zip_infos`, :func:`archive_members`).
    """
    infos = zip_infos(zf, archive_name)
    entries = ((info.orig_filename, info.file_size, info) for info in infos)
    return file_members(entries, archive_name, logger, frame, on_duplicate=on_duplicate)
