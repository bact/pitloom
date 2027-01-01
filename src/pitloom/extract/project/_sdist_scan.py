# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One pass over an sdist archive: every member hashed, the root members
:mod:`pitloom.extract.project.sdist` reads (``PKG-INFO``, the config) and
the project's licence sources kept, each up to its cap.

See also: :mod:`pitloom.extract.project.sdist` (the reader),
:mod:`pitloom.extract.project._sdist_tar` (a tar archive's headers) and
:mod:`pitloom.core.archive_member_names` (member names).
"""

from __future__ import annotations

import errno
import functools
import logging
import posixpath
import tarfile
import zipfile
from collections.abc import Callable, Collection, Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from types import MappingProxyType
from typing import IO, Final, NamedTuple

from pitloom.core.archive_member_names import file_members, zip_infos
from pitloom.core.bounded_zip import BoundedZipFile
from pitloom.core.file_hash import DigestHasher, FileDigests, digest_fields
from pitloom.core.internal_error import reraise_internal
from pitloom.core.lfs_pointer import say_license_pointer
from pitloom.core.path_confine import OutsideRootError, UnreadLinkError
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.project import ProjectFile
from pitloom.core.project_file import PROJECT_FILE_MAX_BYTES
from pitloom.core.wheel_dist_info import (
    MEMBER_READ_ERRORS,
    HeaderBlockOverCap,
    read_header_block,
)
from pitloom.extract._license_detect import (
    LICENSE_FILE_CAP,
    license_source_names,
    member_file,
)
from pitloom.extract._license_file_name import holds_the_licence
from pitloom.extract._license_link import (
    ArchiveLinks,
    is_zip_link,
    say_unread,
    tar_links,
    zip_links,
)
from pitloom.extract._license_outcomes import POINTER, PastCap, Unread, over_cap
from pitloom.extract.project._sdist_tar import CheckedTarFile
from pitloom.messages import code_of
from pitloom.messages.files import (
    SBOM_USE,
    Cap,
    file_unreadable_os_error,
    licence_cap_outcome,
    warn_archive_member_over_cap,
)
from pitloom.messages.wheels import (
    refuse_unreadable_sdist,
    warn_sdist_no_end,
    warn_shared_paths,
)

log = logging.getLogger(__name__)

#: Root members read: metadata (``PKG-INFO``'s header block) and the
#: project's own config (whole).
PKG_INFO = "PKG-INFO"
PYPROJECT = "pyproject.toml"
SETUP_CFG = "setup.cfg"
ROOT_MEMBERS = (PKG_INFO, PYPROJECT, SETUP_CFG)

#: Largest ``pyproject.toml``/``setup.cfg`` member read into memory, as on
#: disk; a larger one is a read failure, as invalid TOML is.
CONFIG_MEMBER_MAX_BYTES = PROJECT_FILE_MAX_BYTES

#: :data:`CONFIG_MEMBER_MAX_BYTES`, as the reader names it.
CONFIG_MEMBER_CAP = Cap(CONFIG_MEMBER_MAX_BYTES, "byte", "config-member")

_CHUNK_BYTES = 8192

#: What a damaged archive raises, but for an :class:`OSError` without an
#: ``errno``: a tar header's field that is no number, where one is due, is a
#: ``ValueError``; the size or the count of headers it states, past what
#: Python can hold, is one of the last three.
_DAMAGED: Final[tuple[type[Exception], ...]] = (
    *MEMBER_READ_ERRORS,
    tarfile.TarError,
    ValueError,
    OverflowError,
    MemoryError,
    RecursionError,
)

#: The links of an archive that has none to name.
_NO_LINKS: Final = ArchiveLinks(MappingProxyType({}), frozenset())


class ArchiveMembers(NamedTuple):
    """Root members read (by basename), and every file's entry. A root
    member over its cap (see :func:`_read_member`) maps to that
    :class:`~pitloom.messages.files.Cap`.
    *licence* holds the project's licence sources by basename (see
    :func:`_licence_member_names`); one over the cap is left out.
    *licence_names* are the basenames of all of those, each read or warned
    about, in the order they are read; *unread* says why each one not read
    was not, and *past* which are past the cap on their count."""

    root: dict[str, bytes | Cap]
    files: list[ProjectFile]
    licence: dict[str, bytes]
    licence_names: tuple[str, ...]
    unread: dict[str, Unread]
    past: PastCap | None


class _HashingReader:
    """*stream*, hashed as it is read."""

    def __init__(self, stream: IO[bytes]) -> None:
        self._stream = stream
        self._hasher = DigestHasher()

    def read(self, size: int, /) -> bytes:
        """Up to *size* bytes of the stream, hashed."""
        chunk = self._stream.read(size)
        self._hasher.update(chunk)
        return chunk

    def digests(self) -> FileDigests:
        """The digests of what has been read."""
        return self._hasher.digests()


def _read_capped(reader: _HashingReader, cap: Cap) -> bytes | Cap:
    """*reader*'s bytes, or *cap* past its limit (the rest not kept)."""
    kept = bytearray()
    while chunk := reader.read(_CHUNK_BYTES):
        kept += chunk
        if len(kept) > cap.limit:
            return cap
    return bytes(kept)


def _read_pkg_info(reader: _HashingReader) -> bytes | Cap:
    """A ``PKG-INFO``'s header block (:func:`read_header_block`, whose caps
    bound a header bomb as well as its size), or the cap it is over."""
    try:
        return read_header_block(reader)
    except HeaderBlockOverCap as over:
        return over.cap


_Keep = Callable[[_HashingReader], bytes | Cap]


def _keep_for(basename: str) -> _Keep:
    """How much of a kept member to read: a ``PKG-INFO``'s header block, a
    config member up to :data:`CONFIG_MEMBER_MAX_BYTES`, a licence source
    up to :data:`~pitloom.extract._license_detect.LICENSE_FILE_MAX_BYTES`."""
    if basename == PKG_INFO:
        return _read_pkg_info
    cap = CONFIG_MEMBER_CAP if basename in ROOT_MEMBERS else LICENSE_FILE_CAP
    return functools.partial(_read_capped, cap=cap)


#: Opens one archive file; ``None`` for one with no content of its own.
_Opener = Callable[[], IO[bytes] | None]
#: One archive file: (install-location name, opener).
_Entry = tuple[str, _Opener]


@contextmanager
def _refused(sdist_path: str | Path, member: str | None = None) -> Iterator[None]:
    """Say an error raised in the block, which only reads the archive
    *sdist_path* (its *member*, if given), as a refusal of it.

    Raises:
        pitloom.messages.CodedOSError: The system refuses to open or read it
            (``file-unreadable``).
        pitloom.messages.CodedValueError: It is damaged, or of another format
            (``sdist-unreadable``).
    """
    try:
        yield
    except (UnreadLinkError, OutsideRootError):
        raise  # where a link leads, for the caller to say
    except _DAMAGED as exc:
        reraise_internal(exc)
        if code_of(exc) is not None:
            raise  # a refusal already, with its own line
        raise refuse_unreadable_sdist(sdist_path, exc, member) from exc
    except OSError as exc:
        # A damaged archive, not the system: no errno (gzip.BadGzipFile), or
        # a seek to an offset no file has, which a ZIP directory states.
        if exc.errno in (None, errno.EINVAL):
            raise refuse_unreadable_sdist(sdist_path, exc, member) from exc
        if is_missing_errno(exc):
            raise
        raise file_unreadable_os_error(exc, file=sdist_path, use=SBOM_USE) from exc


def _read_member(
    open_member: _Opener, keep: _Keep | None, archive: str | Path, name: str
) -> tuple[bytes | Cap | None, FileDigests] | None:
    """Hash the member *name* of *archive* in chunks; with *keep*, return what it
    reads too. ``None`` for one *open_member* does not open."""
    with _refused(archive, name):
        stream = open_member()
        if stream is None:
            return None
        reader = _HashingReader(stream)
        kept: bytes | Cap | None = None
        with stream:
            if keep is not None:
                kept = keep(reader)
            while reader.read(_CHUNK_BYTES):
                pass
    return kept, reader.digests()


def _root_parts(name: str) -> tuple[str, str] | None:
    """``(top directory, basename)`` of a root-level member, else ``None``."""
    parts = name.split("/")
    return (parts[0], parts[1]) if len(parts) == 2 else None


def _top_directory(names: list[str], members: tuple[str, ...]) -> str | None:
    """The top directory holding the first root-level member of *members*
    (in that order, archive order within one), else ``None``."""
    roots = [parts for parts in map(_root_parts, names) if parts is not None]
    return next((t for m in members for t, base in roots if base == m), None)


def _licence_member_names(
    names: list[str], links: Iterable[str], archive: str
) -> tuple[list[str], PastCap | None]:
    """The licence sources (:func:`~pitloom.extract._license_detect.\
license_source_names`) among the root-level members of the project's top
    directory: the one holding the first root-level ``PKG-INFO``, else
    ``pyproject.toml``, else ``setup.cfg``, in archive order, as
    :func:`_scan` picks those; after them, those among its *links* that are
    not among *names*; and the basenames of those past the cap. *archive*
    names the sdist, for the warning of too many."""
    top = _top_directory(names, ROOT_MEMBERS)
    files, linked = (
        [base for t, base in filter(None, map(_root_parts, group)) if t == top]
        for group in (names, set(links).difference(names))
    )
    kept, past = license_source_names(files, archive, linked)
    return [f"{top}/{base}" for base in kept], past


def _project_path(name: str, strip_top: str | None) -> str:
    """The project-relative path of member *name*: without its top
    directory *strip_top*; a member outside it keeps its name."""
    if strip_top is not None and name.startswith(f"{strip_top}/"):
        return name[len(strip_top) + 1 :]
    return name


def _warn_shared_paths(files: list[ProjectFile], archive: str) -> None:
    """One ``WARNING:`` when members of *archive* share a project path (a
    member outside the top directory next to one inside it, as in a
    malformed sdist; ``archive-member-conflict``)."""
    seen: set[str] = set()
    shared: dict[str, None] = {}
    for file in files:
        if file.physical_path in seen:
            shared[file.physical_path] = None
        seen.add(file.physical_path)
    if shared:
        warn_shared_paths(log, archive, list(shared))


def _wanted_root(name: str, basename: str, members: ArchiveMembers) -> bool:
    """Whether *name* is the first root-level member of its
    :data:`ROOT_MEMBERS` *basename* seen."""
    return (
        _root_parts(name) is not None
        and basename in ROOT_MEMBERS
        and basename not in members.root
    )


def _keep_licence(
    members: ArchiveMembers,
    content: bytes | Cap,
    digest: FileDigests,
    kept_as: Iterable[str],
    archive: str,
) -> None:
    """Add to *members* the bytes of the one member of *archive* that is each
    licence source of *kept_as*, by its basename, or why it is not read: over
    the cap, warned about, or a Git LFS pointer, said."""
    for name in kept_as:
        basename = name.rsplit("/", 1)[-1]
        is_open = holds_the_licence(basename)
        if isinstance(content, Cap):
            outcome = licence_cap_outcome(is_open)
            warn_archive_member_over_cap(log, content, archive, name, outcome)
            members.unread[basename] = over_cap(content)
        elif digest.lfs_pointer is not None:
            shown = f"{Path(archive).name}:{basename}"
            key = f"{archive}:{name}"
            say_license_pointer(shown, once=key, shipped=True, licence_open=is_open)
            members.unread[basename] = POINTER
        else:
            members.licence[basename] = content


def _licence_sources(
    names: list[str], links: ArchiveLinks, archive: str
) -> tuple[ArchiveMembers, dict[str, list[str]]]:
    """What a scan of *archive*, whose files are *names*, starts with: its
    licence sources, none read yet, and each member to read, with the sources
    it is (itself, and its *links*)."""
    kept, past = _licence_member_names(names, links.links, archive)
    linked, failed = _linked_licences(kept, links, set(names), archive)
    sources = {name: [name] for name in kept}
    for member, ones in linked.items():
        sources.setdefault(member, []).extend(ones)
    basenames = tuple(name.rsplit("/", 1)[-1] for name in kept)
    unread = {name.rsplit("/", 1)[-1]: why for name, why in failed.items()}
    return ArchiveMembers({}, [], {}, basenames, unread, past), sources


def _scan(
    entries: Sequence[_Entry],
    *,
    archive: str,
    root_only: bool = False,
    links: ArchiveLinks = _NO_LINKS,
) -> ArchiveMembers:
    """Hash every member; keep the first root-level member of each
    :data:`ROOT_MEMBERS` basename, archive order deciding a tie between
    two top-level directories, and the licence sources of
    :func:`_licence_member_names` (one over the cap warned about, as
    *archive*'s file name:name, and left out; so is a Git LFS
    pointer, said). A file keeps its own digests, a pointer's too, as the
    archive holds it, flagged (``lfs_pointer``). Repeats of one name never get here:
    :func:`~pitloom.core.archive_member_names.file_members` keeps the
    last, as unpacking leaves it. With *root_only*, open only the root
    members and list no files or licence sources. Files come in archive
    order; :func:`~pitloom.extract.project.sdist.read_sdist` sorts them. A
    file's ``physical_path`` is its project-relative path: its name
    without the top directory holding the first root-level ``PKG-INFO``
    (none: no strip); a member outside it keeps its name. A licence source
    that is one of the *links* of the archive is read as the member it leads to
    (:func:`_linked_licences`)."""
    strip_top = _top_directory([e[0] for e in entries], (PKG_INFO,))
    names = [] if root_only else [e[0] for e in entries]
    members, sources = _licence_sources(names, links, archive)
    for name, open_member in entries:
        basename = name.rsplit("/", 1)[-1]
        wanted = _wanted_root(name, basename, members)
        if root_only and not wanted:
            continue
        kept_as = sources.get(name, [])
        keep = _keep_for(basename) if wanted or kept_as else None
        read = _read_member(open_member, keep, archive, name)
        if read is None:
            continue
        content, digest = read
        if wanted and content is not None:
            members.root[basename] = content
        elif content is not None:
            _keep_licence(members, content, digest, kept_as, archive)
        if not root_only:
            members.files.append(
                ProjectFile(
                    physical_path=_project_path(name, strip_top),
                    distribution_path=name,
                    **digest_fields(digest, bytes_as_is=True),
                )
            )
    _warn_shared_paths(members.files, archive)
    return members


def _linked_licences(
    names: Iterable[str], links: ArchiveLinks, files: Collection[str], archive: str
) -> tuple[dict[str, list[str]], dict[str, Unread]]:
    """The members of *archive* that are read for those of *names*, its licence
    sources, that are among its *links*, each with those links (none for a
    directory); and those that lead to no member, said, with why: outside, where the
    link leaves the project directory
    (:func:`~pitloom.extract._license_link.say_unread`)."""
    found: dict[str, list[str]] = {}
    failed: dict[str, Unread] = {}
    for name in names:
        if name not in links.links:
            continue
        try:
            with _refused(archive, name):
                top = name.partition("/")[0]
                member = links._replace(top=top).follow(name, files)
        except (UnreadLinkError, OutsideRootError) as failure:
            shown = member_file(name.split("/", 1)[1], Path(archive).name)
            is_open = holds_the_licence(name)
            key = f"{archive}:{name}"
            failed[name] = say_unread(failure, shown, key, licence_open=is_open)
            continue
        if member is not None:
            found.setdefault(member, []).append(name)
    return found, failed


def _tar_entries(
    tf: CheckedTarFile, logger: logging.Logger | None, archive_name: str
) -> Iterator[_Entry]:
    files = ((m.name, m.size, m) for m in tf.getmembers() if m.isfile())
    if logger is not None and not tf.has_end:
        warn_sdist_no_end(logger, archive_name)
    for name, member in file_members(files, archive_name, logger, dot_prefix_ok=True):
        yield name, functools.partial(tf.extractfile, member)


def _zip_entries(
    zf: zipfile.ZipFile, logger: logging.Logger | None, archive_name: str
) -> Iterator[_Entry]:
    infos = [i for i in zip_infos(zf, archive_name) if not is_zip_link(i)]
    files = ((info.orig_filename, info.file_size, info) for info in infos)
    for name, info in file_members(files, archive_name, logger):
        yield name, functools.partial(zf.open, info)


@contextmanager
def _opened(
    sdist_path: Path, logger: logging.Logger | None
) -> Iterator[tuple[list[_Entry], ArchiveLinks]]:
    """The files of the archive *sdist_path*, open while in the context, and
    its links.

    Raises:
        pitloom.messages.CodedOSError: The system refuses to open or read it
            (``file-unreadable``).
        pitloom.messages.CodedValueError: It is damaged, or of another format
            (``sdist-unreadable``), or it is over a cap (``over-cap``).
    """
    archive: zipfile.ZipFile | CheckedTarFile
    with _refused(sdist_path):
        if sdist_path.name.lower().endswith(".zip"):
            archive = BoundedZipFile(sdist_path, "r")
        else:
            archive = CheckedTarFile.open(sdist_path, "r:*")
    with archive:
        with _refused(sdist_path):
            if isinstance(archive, zipfile.ZipFile):
                entries = list(_zip_entries(archive, logger, sdist_path.name))
                links = zip_links(archive)
            else:
                entries = list(_tar_entries(archive, logger, sdist_path.name))
                links = tar_links(archive)
        # Outside: an error of the caller's own is not the sdist's.
        yield entries, links


def scan_archive(sdist_path: Path, *, root_only: bool = False) -> ArchiveMembers:
    """Scan the archive's members under their normalised names. Member-name
    warnings come from the full scan only: a *root_only* read serves
    ``--verbose`` source reporting, whose run reads the archive in full."""
    with _opened(sdist_path, None if root_only else log) as (entries, links):
        return _scan(entries, root_only=root_only, archive=str(sdist_path), links=links)


def read_named_member(sdist_path: Path, file: str) -> bytes | Unread | None:
    """The bytes of *file*, a path in the project the archive *sdist_path*
    holds, that its metadata names as the licence; ``None`` when it has no such
    file, and why it is not read when it is over the cap or a link to no
    member, warned about."""
    path = posixpath.normpath(file)
    with _opened(sdist_path, None) as (found, links):
        entries = dict(found)
        name = f"{_top_directory(list(entries), ROOT_MEMBERS)}/{path}"
        linked, failed = _linked_licences([name], links, entries, str(sdist_path))
        if name in failed:
            return failed[name]
        member = next(iter(linked), name)
        opener = entries.get(member, lambda: None)
        keep = functools.partial(_read_capped, cap=LICENSE_FILE_CAP)
        read = _read_member(opener, keep, sdist_path, member)
    if read is None:
        return None
    content, _ = read
    if isinstance(content, Cap):
        outcome = licence_cap_outcome(holds_the_licence(name))
        warn_archive_member_over_cap(log, content, str(sdist_path), name, outcome)
        return over_cap(content)
    return content
