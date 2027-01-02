# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Core Metadata (``METADATA``, ``PKG-INFO``) as text, whatever its bytes.

The format is UTF-8, but old builds wrote Latin-1. The readers whose values
an SBOM states decode through here, so one stray byte costs a character and
not the file, and each says so through :func:`say_core_metadata`.

See also: :mod:`pitloom.messages.text` (the lines) and
:mod:`pitloom.extract.env_left_out` (packages ``pipdeptree`` passes over).
"""

from __future__ import annotations

import csv
import email.message
import email.parser
import errno
import logging
import os
import re
import zipfile
from collections.abc import Iterable
from importlib.metadata import Distribution, PackagePath
from pathlib import Path
from typing import Any, Final, NamedTuple

from pitloom.core._models_wheel_types import is_dist_info_path
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_confine import NotRegularFileError, open_regular_file
from pitloom.core.path_probe import is_special_file, stat_if_present
from pitloom.core.wheel_dist_info import HeaderBlockOverCap, read_header_block
from pitloom.messages.text import (
    warn_identity_replaced,
    warn_metadata_no_headers,
    warn_metadata_not_utf8,
)

__all__ = [
    "IDENTITY",
    "OLD_FILE_LISTS",
    "REPLACEMENT",
    "CoreMetadataText",
    "decode_core_metadata",
    "distribution_metadata_text",
    "distribution_name",
    "installed_files",
    "located",
    "say_core_metadata",
]

#: Where an installed distribution has its Core Metadata: the first there. The
#: last is an old ``.egg-info`` that is one file.
_DIST_FILES: Final = ("METADATA", "PKG-INFO", "")
#: What bytes that are not UTF-8 are read as.
REPLACEMENT: Final = "\ufffd"
#: A byte-order mark some editors put first; no header's name holds it.
_BOM: Final = "\ufeff"
#: A line as the email parser splits them: not at a form feed or U+2028.
_LINE: Final = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+")
#: The path, hash and size of a ``RECORD``; more, for a path with a comma that
#: is not in quotes.
_COLUMNS: Final = 3
#: How the email parser tells a line of the headers from any other.
_HEADER: Final = re.compile(r"From |[!-9;-~]*:|[ \t]")
#: A line that may be one whose name did not decode.
_MAYBE_HEADER: Final = re.compile(r"[^\s:]*:")
#: The headers that say which release it is: no name and no version holds
#: :data:`REPLACEMENT`, so one that does states neither.
IDENTITY: Final = ("name", "version")


class CoreMetadataText(NamedTuple):
    """Core Metadata as text, and what there is to say of it."""

    text: str
    #: A header an SBOM can hold (any but ``Description``; the body is the
    #: description too) has a :data:`REPLACEMENT`.
    replaced: bool = False
    #: Those of ``name`` and ``version`` left out of the text for one, so
    #: that it states none.
    unstated: tuple[str, ...] = ()
    #: There is text, and no header can be read in it.
    no_headers: bool = False


def decode_core_metadata(raw: bytes) -> CoreMetadataText:
    """*raw* as text without a byte-order mark, what is not UTF-8 read as
    :data:`REPLACEMENT`, and a ``Name`` or ``Version`` that holds one left
    out."""
    try:
        return _judged(raw.decode("utf-8"), decoded=True)
    except UnicodeDecodeError:
        return _judged(raw.decode("utf-8", errors="replace"), decoded=False)


def _judged(text: str, *, decoded: bool) -> CoreMetadataText:
    """What there is to say of *text*. When all of it *decoded*, a
    :data:`REPLACEMENT` is of the file: an earlier tool put it there. The
    first header of a name is the one that states it, as for the parser."""
    bare = text.removeprefix(_BOM)
    fields, rest = _split(bare)
    first = {_name(field): field for field in reversed(fields)}
    dropped = [name for name in IDENTITY if REPLACEMENT in first.get(name, "")]
    kept = [
        field
        for field in fields
        if (name := _name(field)) not in IDENTITY
        or not (name in dropped or REPLACEMENT in field)
    ]
    if rest.startswith("\n") and kept and kept[-1].endswith("\r"):
        rest = "\n" + rest  # still an empty line, no end of the header before
    return CoreMetadataText(
        "".join(kept) + rest,
        replaced=not decoded and (len(kept) < len(fields) or _touched(kept, rest)),
        unstated=tuple(dropped),
        no_headers=bool(text) and not _headers(bare).keys(),
    )


def _headers(text: str) -> email.message.Message:
    return email.parser.HeaderParser().parsestr(text)


def _name(field: str) -> str:
    return field.partition(":")[0].lower()


def _split(text: str) -> tuple[list[str], str]:
    """The headers of *text*, each with the lines it is folded over, and the
    rest, as the email parser has them: a line of white space continues the
    header before it, and an empty line or one that is no header ends them."""
    fields: list[list[str]] = []
    rest = ""
    for line in _LINE.finditer(text):
        if not _HEADER.match(line[0]):
            rest = text[line.start() :]
            break
        if fields and line[0][0] in " \t":
            fields[-1].append(line[0])
        else:
            fields.append([line[0]])
    return ["".join(lines) for lines in fields], rest


def _touched(fields: list[str], rest: str) -> bool:
    """Whether one of *fields* an SBOM can hold has a :data:`REPLACEMENT`, or
    a header whose own name has one ended them, at the start of *rest*."""
    lost = _MAYBE_HEADER.match(rest)
    return bool(lost and REPLACEMENT in lost[0]) or any(
        REPLACEMENT in value
        for name, value in _headers("".join(fields)).items()
        if name.lower() != "description"
    )


def say_core_metadata(
    log: logging.Logger,
    read: CoreMetadataText,
    *,
    file: str | None = None,
    package: str | None = None,
) -> None:
    """The one ``WARNING:`` on *log* of what is wrong with *read*, if
    anything: the Core Metadata *file*, or that of the installed *package*."""
    if read.no_headers:
        warn_metadata_no_headers(log, file=file, package=package)
    elif read.replaced:
        warn_metadata_not_utf8(log, file=file, package=package, unstated=read.unstated)
    elif read.unstated:
        warn_identity_replaced(log, read.unstated, file=file, package=package)


#: The lists of files :mod:`importlib.metadata` reads for one without a
#: ``RECORD``, in its order: of an ``.egg-info``.
OLD_FILE_LISTS: Final = ("installed-files.txt", "SOURCES.txt")


#: The ``read_text`` of a distribution in a folder, by where it is defined:
#: Python's, and that of the backport, whose finder is asked first once any package
#: has imported it.
_FOLDER_READERS: Final = tuple(
    (module, "PathDistribution.read_text")
    for module in ("importlib.metadata", "importlib_metadata")
)


def _place(dist: Distribution) -> Any:
    """The metadata folder of *dist* (its file, for an old ``.egg-info``): a
    :class:`~pathlib.Path`, or another object, as in an archive."""
    return getattr(dist, "_path", None)  # no public name (3.10 to 3.14)


def _folder(dist: Distribution) -> Path | None:
    """:func:`_place` of *dist*, or ``None`` for one in an archive or of a finder
    of its own."""
    folder = _place(dist)
    return folder if isinstance(folder, Path) else None


def _in_archive(place: object) -> bool:
    """Whether *place* is in a ZIP archive on ``sys.path``: a
    :class:`zipfile.Path`, or that of ``zipp``, which the backport has."""
    module = type(place).__module__
    return isinstance(place, zipfile.Path) or module.partition(".")[0] == "zipp"


def _refuse_special(dist: Distribution, name: str) -> None:
    """Refuse the file *name* of *dist* that is not one to read.

    Raises:
        pitloom.core.path_confine.NotRegularFileError: It is a FIFO, a socket
            or a device, whose read may never end.
    """
    folder = _folder(dist)
    if folder is not None and is_special_file(folder / name):
        raise NotRegularFileError


def _text(dist: Distribution, name: str) -> str | None:
    """The text of the file *name* of *dist*, ``""`` for none, ``None`` for what
    a finder that is not Python's gives as text and is none; as
    :func:`_refuse_special` does for one whose read may never end."""
    _refuse_special(dist, name)
    text: object = dist.read_text(name) or ""
    return text if isinstance(text, str) else None


def _open_member(path: Any) -> Any:
    return path.open("rb")


def _header_bytes(path: Any) -> bytes:
    """The headers of the metadata file *path* (:func:`_place`), the description
    after them left unread, with the line ends :meth:`Distribution.read_text` gives.

    Raises:
        OSError: It is not there, no regular file, or cannot be read.
        pitloom.core.wheel_dist_info.HeaderBlockOverCap: They are over the cap.
    """
    opened: Any = open_regular_file if isinstance(path, Path) else _open_member
    with opened(path) as stream:
        block = read_header_block(stream)
    return block.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def _raw(dist: Distribution, name: str) -> str | bytes | None:
    """The headers in the file *name* of *dist*, as bytes, or the text of one of a
    finder of its own (bytes when it did not decode); ``""``
    when it is not there or cannot be opened, ``None`` when it is not read for
    another reason: a member of a ZIP archive on ``sys.path`` that is damaged,
    or an error of its finder, which may be any package's own.

    Raises:
        pitloom.core.wheel_dist_info.HeaderBlockOverCap: As
            :func:`_header_bytes`.
    """
    reader = getattr(type(dist), "read_text", None)
    where = (getattr(reader, one, None) for one in ("__module__", "__qualname__"))
    is_python_s = tuple(where) in _FOLDER_READERS
    place: Any = _place(dist) if is_python_s else None
    try:
        if isinstance(place, Path) or _in_archive(place):
            return _header_bytes(place / name) or ""
        return _text(dist, name)
    except HeaderBlockOverCap:
        raise
    except OSError:  # what read_text() lets through: a looped link, an I/O error
        return ""
    except UnicodeDecodeError as exc:
        # The whole file: read_text() decodes it in one piece.
        return bytes(exc.object)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        return None


def _first_raw(dist: Distribution) -> str | bytes | None:
    """:func:`_raw` of the first of :data:`_DIST_FILES` that is not empty."""
    return next((raw for name in _DIST_FILES if (raw := _raw(dist, name)) != ""), "")


def distribution_metadata_text(dist: Distribution) -> CoreMetadataText:
    """The Core Metadata of the installed *dist*, as
    :func:`decode_core_metadata` gives it: its raw ``METADATA``, else
    ``PKG-INFO``, else an old single-file ``.egg-info``; no text for none, or
    for one whose headers are over the cap. One that is not read (:func:`_raw`)
    has no header that can be read."""
    try:
        raw = _first_raw(dist)
    except HeaderBlockOverCap:
        return CoreMetadataText("")
    if raw is None:
        return CoreMetadataText("", no_headers=True)
    if isinstance(raw, bytes):
        return decode_core_metadata(raw)
    return _judged(raw, decoded=True)


def distribution_name(dist: Distribution) -> str | None:
    """The ``Name`` that :func:`distribution_metadata_text` of *dist* states,
    ``""`` for none that can be read, from its headers alone; ``None`` when
    there is no metadata at all. Of headers over the cap, those before it."""
    try:
        raw = _first_raw(dist)
    except HeaderBlockOverCap as over:
        raw = over.read
    if raw == "":
        return None
    if raw is None:
        return ""
    text = raw if isinstance(raw, str) else raw.decode("utf-8", errors="replace")
    fields, _ = _split(text.removeprefix(_BOM))
    field = next((one for one in fields if _name(one) == "name"), "")
    return "" if REPLACEMENT in field else " ".join(field.partition(":")[2].split())


def _rows(text: str) -> tuple[list[list[str]], bool]:
    """The rows of the ``RECORD`` *text*, the path of one :mod:`csv` cannot
    read as it is written, and whether one under a ``.dist-info`` is lost: a
    quote never closed, or closed late, takes the rows after it in, up to the field
    limit of :mod:`csv` or the end, and its own path is not known."""
    lines = text.splitlines()
    reader = csv.reader((f"{line}\n" for line in lines), strict=True)
    rows: list[list[str]] = []
    lost = False
    while True:
        start = reader.line_num
        try:
            row, own = next(reader), 1
        except StopIteration:
            return rows, lost
        except csv.Error:
            row = [lines[start].partition(",")[0]]
            own = 0 if lines[start].startswith('"') else 1
        rows.append(row)
        taken = lines[start + own : reader.line_num]
        lost = lost or any(".dist-info" in line for line in taken)


def _names_dist_info(paths: Iterable[object]) -> bool:
    return any(is_dist_info_path(str(path)) for path in paths)


def _record(dist: Distribution) -> str | None:
    """The text of the ``RECORD`` of *dist*, ``""`` for none; ``None`` for a
    damaged member of a ZIP archive, or what ends its read (a looped link, an
    I/O error, an error of its finder)."""
    try:
        return _text(dist, "RECORD")
    except UnicodeDecodeError as exc:
        return bytes(exc.object).decode("utf-8", errors="replace")
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        return None


def located(dist: Distribution, path: str | os.PathLike[str]) -> Any:
    """Where the finder of *dist*, which may be any package's own, says the
    installed file *path* is: a path of the system (no bytes), or another
    object (a :class:`zipfile.Path`, or the like of a backport, in a ZIP
    archive on ``sys.path``);
    ``None`` when it cannot say."""
    try:
        place = dist.locate_file(path)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        return None
    return os.fsdecode(place) if isinstance(place, bytes) else place


def _is_there(dist: Distribution, path: PackagePath) -> bool:
    """Whether the installed file *path* of *dist* is there, one the system
    refuses to look at included: its reader says so. One no file can have is
    not, nor one its finder cannot place (:func:`located`)."""
    place = located(dist, path)
    try:
        if isinstance(place, (str, os.PathLike)):
            return _on_system(place)
        return bool(place.exists())
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:  # a NUL, or no path
        reraise_internal(exc)
        return False


def _on_system(place: str | os.PathLike[str]) -> bool:
    try:
        return stat_if_present(place) is not None
    except OSError as exc:
        return exc.errno not in (errno.ENAMETOOLONG, errno.EINVAL)


def _files_by_row(dist: Distribution, record: str) -> tuple[list[PackagePath], bool]:
    """:func:`installed_files`, each row of the ``RECORD`` text on its own."""
    rows, partial = _rows(record)
    found: list[PackagePath] = []
    unread = []
    for row in filter(None, rows):
        doubtful = len(row) > _COLUMNS or REPLACEMENT in row[0] or "\n" in row[0]
        if found and not doubtful and ".dist-info" not in row[0]:
            continue  # its place on the disk would tell nothing more
        path = PackagePath(row[0])
        path.dist = dist
        if _is_there(dist, path):
            found.append(path)
        elif REPLACEMENT in row[0] or "\n" in row[0]:
            unread.append(path)
        if len(row) > _COLUMNS:  # where its path ends is not known
            unread.append(path)
    if _names_dist_info(unread) or (unread and not _names_dist_info(found)):
        partial = True
    return found, partial


def _listed_as_installed(dist: Distribution) -> list[PackagePath] | None:
    """The files that are there of the ``installed-files.txt`` of *dist*, which
    names them from its own folder, or ``None`` for none or an empty one. Python
    3.10 does not read it: it is read here on every version."""
    folder, text = _folder(dist), dist.read_text(OLD_FILE_LISTS[0])
    if folder is None or not text:
        return None
    root = os.path.realpath(folder.parent)
    found = []
    for line in text.splitlines():
        place = os.path.relpath(os.path.realpath(folder / line), root)
        path = PackagePath(Path(place).as_posix())
        path.dist = dist
        if _is_there(dist, path):
            found.append(path)
    return found


def installed_files(dist: Distribution) -> tuple[list[PackagePath], bool]:
    """The files *dist* lists that are there: of a ``RECORD``, those under a
    ``.dist-info``, and of the others one at least when any is, since each is
    looked for on the disk and a package may list many. And whether it could
    not be read, or not in full, so that one under its ``.dist-info`` may be
    missing. One the system refuses to open is as none: ``[]``, and not said
    here (:func:`~pitloom.extract.env_left_out.refused_record`).

    :attr:`importlib.metadata.Distribution.files` is asked only without a
    ``RECORD``: a byte that is not UTF-8, a blank line, a size that is no
    number, a path longer than a file may have or one over the field limit of
    :mod:`csv` ends it in an error, and so does a file the system refuses to
    look at (Python 3.13; 3.14 leaves it out). A quote never closed gives it
    one long path."""
    record = _record(dist)
    if record is None:
        return [], True
    if record:
        found, partial = _files_by_row(dist, record)
        # It lists its own .dist-info: one in UTF-16 decodes, with NULs.
        return found, partial or (not _names_dist_info(found) and "\0" in record)
    try:
        for name in OLD_FILE_LISTS:  # dist.files would wait for one
            _refuse_special(dist, name)
        listed = _listed_as_installed(dist)
        return (list(dist.files or ()) if listed is None else listed), False
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        return [], False
