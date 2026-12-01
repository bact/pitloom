# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Write SBOM text with ``\\n`` line endings and UTF-8, on every platform.

Text mode translates ``\\n`` to ``\\r\\n`` on Windows, so the same SBOM would
have different bytes there -- and a Windows console's code page may not
encode it at all. Every SBOM, fragment or registry file Pitloom writes goes
through here.

See also: :mod:`tests.test_sbom_io` (the guard that no other text write
appears in ``src/``).
"""

from __future__ import annotations

import contextlib
import errno
import os
import secrets
import stat
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import TextIO, cast

from pitloom.core.current_dir import absolute_path
from pitloom.core.given_path import given_spelling
from pitloom.messages import code_of
from pitloom.messages.config import Parameter, invalid_value, require_path_argument
from pitloom.messages.files import SBOM_USE, file_unwritable_error
from pitloom.messages.targets import is_empty_input

#: The ``-o`` value that means "write to standard output".
STDOUT = "-"


def is_stdout(output_path: Path | str | None) -> bool:
    """Whether *output_path* is ``-``: the SBOM is then all of stdout, so no
    data line may follow it there."""
    return output_path is not None and str(output_path) == STDOUT


def open_text_lf(path: Path | str | int) -> TextIO:
    """Open *path* (or an open file descriptor, which the result then owns)
    for writing UTF-8 text with ``\\n`` line endings."""
    return open(path, "w", encoding="utf-8", newline="\n")  # noqa: SIM115


def write_text_lf(path: Path | str, text: str) -> None:
    """Write *text* to *path* as UTF-8 with ``\\n`` line endings."""
    with open_text_lf(path) as f:
        f.write(text)


#: Characters of the target's name a temporary name keeps: at most 4 UTF-8
#: bytes each plus 22 of its own is 150 bytes, within a 255-byte name limit.
_TEMP_NAME_CHARS = 32


def _temporary_name(name: str) -> str:
    """A random, hidden name for a file written beside *name*: the start of
    *name*, so a name at the file system's limit still has room for it."""
    return f".{name[:_TEMP_NAME_CHARS]}.{secrets.token_hex(8)}.tmp"


def replace_text_lf(path: Path | str, text: str) -> None:
    """Write *text* to *path* as :func:`write_text_lf` does, atomically: into
    a new file beside it, then :func:`os.replace` over it, so a reader never
    sees part of either version.

    A symlink at *path* keeps pointing at the replaced file, which keeps its
    permission bits; a new file gets the umask's, as with ``open()``. A file
    this process may not write raises ``PermissionError``, as ``open()``
    would: replacing its directory entry would bypass its mode. The
    temporary name is random, created exclusively and written through that
    one descriptor, so two processes never write one file; on failure it is
    removed and *path* is left as it was.

    A directory that refuses the temporary file (read-only, while the file
    in it is writable) gets the file written in place instead, as
    :func:`write_text_lf` does; with no file there, the ``PermissionError``
    names *path*, never the temporary file.
    """
    target = os.path.realpath(path)
    if os.path.exists(target) and not os.access(target, os.W_OK):
        raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), str(path))
    directory, name = os.path.split(target)
    temp = os.path.join(directory, _temporary_name(name))
    # O_BINARY: a Windows descriptor is text mode by default, adding CRs.
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    try:
        descriptor = os.open(temp, flags, 0o666)
    except PermissionError as exc:
        if not os.path.isfile(target):
            raise PermissionError(exc.errno, exc.strerror, str(path)) from exc
        # Not atomic: a reader may see the file truncated or part-written.
        write_text_lf(target, text)
        return
    try:
        with open_text_lf(descriptor) as f:
            f.write(text)
        with contextlib.suppress(FileNotFoundError):
            os.chmod(temp, stat.S_IMODE(os.stat(target).st_mode))
        os.replace(temp, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temp)
        raise


def write_stdout_lf(text: str) -> None:
    """Write *text* to standard output as UTF-8 bytes, ending in exactly one
    trailing ``\\n`` if it had none, whatever the console's encoding and
    newline translation."""
    data = text if text.endswith("\n") else f"{text}\n"
    sys.stdout.flush()
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is None:  # a text-only replacement stream, e.g. io.StringIO
        sys.stdout.write(data)
        return
    buffer.write(data.encode("utf-8"))
    buffer.flush()


@contextlib.contextmanager
def coded_write(file: str | os.PathLike[str], *, use: str = SBOM_USE) -> Iterator[None]:
    """Say a write of *file* (as the line names it) the system refuses as
    ``file-unwritable`` for *use* (one of
    :data:`~pitloom.messages.READ_USES`, the SBOM by default): an
    :class:`OSError` that carries a
    code of ours (a refused read of a wheel, coded where it is read by
    :func:`~pitloom.core.wheel_dist_info.refuse_unreadable`) passes as it
    is."""
    try:
        yield
    except OSError as exc:
        if code_of(exc) is not None:
            raise
        raise file_unwritable_error(exc, file=file, use=use) from exc


def refuse_empty_output(output_path: Path | str | None) -> None:
    """Refuse an *output_path* spelt as nothing (``""``): ``option-invalid``
    (``non-empty``) naming ``output_path``, as the CLI's ``-o ""`` is. Each
    library entry calls it first, before anything is read or written.

    Raises:
        pitloom.messages.CodedTypeError: *output_path* is not a path
            (``option-invalid``), refused here, not at the write.
        pitloom.messages.CodedValueError: *output_path* is ``""``.
    """
    if output_path is not None:
        refuse_empty_path(output_path, "output_path")


def is_named_path(value: object) -> bool:
    """Whether *value* is a path (a ``str`` or an :class:`os.PathLike`) not
    spelt as nothing (``""``), which :class:`pathlib.Path` would read as
    the current directory: the test :func:`refuse_empty_path` refuses by."""
    return isinstance(value, (str, os.PathLike)) and not is_empty_input(value)


def refuse_empty_path(value: object, name: str) -> None:
    """Refuse *value*, given to the library parameter *name* that takes a
    path Pitloom writes or looks in (``output_path``, ``project_dir``,
    ``sbom_path``), when it is not a path or is spelt as nothing (``""``),
    which :class:`pathlib.Path` would read as the current directory: the
    library twin of the CLI's ``-o ''`` or ``--project-dir ''``.

    Raises:
        pitloom.messages.CodedTypeError: *value* is not a ``str`` or an
            :class:`os.PathLike` (``option-invalid``).
        pitloom.messages.CodedValueError: *value* is spelt ``""``
            (``option-invalid``, ``non-empty``).
    """
    require_path_argument(value, name)
    if not is_named_path(value):
        # A str or a typed spelling is named as text, another PathLike by type.
        path = cast("str | os.PathLike[str]", value)
        raise invalid_value(Parameter(name), "non-empty", got=given_spelling(path))


def write_sbom_output(sbom_json: str, output_path: Path | str | None) -> None:
    """Write an SBOM to *output_path*, to standard output for ``-``, or
    nowhere for ``None``: the one ``-o`` write of every surface. A write
    the system refuses is ``file-unwritable`` for *output_path* as given
    (:func:`coded_write`). Standard output is no file: a write to it fails
    as every command's does.

    Raises:
        pitloom.messages.CodedOSError: The system refused the write.
        pitloom.messages.CodedValueError: *output_path* is ``""``
            (:func:`refuse_empty_output`), or relative with the current
            directory gone (``file-unreadable``, ``DIR=.``).
    """
    if output_path is None:
        return
    refuse_empty_output(output_path)
    if is_stdout(output_path):
        write_stdout_lf(sbom_json)
        return
    absolute_path(output_path)  # a gone cwd is DIR=., not a failed write
    with coded_write(output_path):
        write_text_lf(output_path, sbom_json)


__all__ = [
    "STDOUT",
    "coded_write",
    "is_stdout",
    "open_text_lf",
    "refuse_empty_output",
    "replace_text_lf",
    "write_sbom_output",
    "write_stdout_lf",
    "write_text_lf",
]
