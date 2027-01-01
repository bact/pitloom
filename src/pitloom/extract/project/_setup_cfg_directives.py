# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``setup.cfg`` value directives: ``file:`` and ``attr:``.

See also: :mod:`pitloom.extract.project.setuptools_cfg` (the reader).
"""

from __future__ import annotations

import configparser
import logging
import posixpath
import re
from collections.abc import Callable, Sequence
from functools import partial
from pathlib import Path

from pitloom.core import claim as cm
from pitloom.core.claim_entry import claims_entry
from pitloom.core.field_origin import FieldOrigin, origin_source, stated_claim_entry
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_confine import NotRegularFileError, open_inside
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.pep440 import parse_version
from pitloom.core.placeholder_words import is_placeholder_word
from pitloom.core.project import project_relative_or_fallback
from pitloom.core.source_path import SourceNames, label_names
from pitloom.extract._license_detect import decode_text
from pitloom.extract.project._package_dir import (
    PackageDirs,
    setup_files_package_dirs,
)
from pitloom.extract.project._static_module import (
    MAX_ATTR_VERSION_CHARS,
    VersionTooLongError,
    module_files,
    static_version,
)
from pitloom.extract.python_parse import python_limit
from pitloom.logging_config import once_path
from pitloom.messages import CodedValueError, emit
from pitloom.messages.files import (
    Cap,
    warn_file_unreadable,
    warn_over_cap,
)
from pitloom.messages.metadata import (
    LISTED_NOT_FOUND_LINE,
    METADATA_INVALID,
    METADATA_MALFORMED,
    PYTHON_LIMIT_LINE,
    relay_coded_warning,
)

log = logging.getLogger(__name__)

# Matches "file: some/path" or "attr: module.attribute"; a "file:" list may
# be wrapped across lines, as setuptools reads it.
_DIRECTIVE_RE = re.compile(r"^(file|attr):\s*(.+)$", re.DOTALL)
#: Largest file a ``file:`` directive, or an ``attr:`` one's module, is read
#: from (``setup.cfg``, and the ``pyproject.toml`` dynamic version); a larger
#: one is skipped, warned.
MAX_LISTED_FILE_BYTES = 1024 * 1024


def _read_listed_bytes(
    project_dir: Path, name: str, what: str, *, regular_only: bool = False
) -> tuple[bool, bytes | None]:
    """``(found, content)`` for the file *name* a directive lists, opened as
    written and only inside *project_dir*
    (:func:`~pitloom.core.path_confine.open_inside`). A missing one (a
    dangling symlink too) is ``(False, None)``, silently, as setuptools
    skips it; so is one that is no regular file, with *regular_only*. One
    that is not read (outside the project, not a regular
    file, no permission, over :data:`MAX_LISTED_FILE_BYTES`) is ``(True,
    None)`` with one ``WARNING:`` per file and *what* (e.g. ``"setup.cfg
    metadata.version"``) per process, since one run reads a project more
    than once, naming the file as written."""
    path = project_dir / name
    try:
        with open_inside(path, project_dir) as handle:
            raw = handle.read(MAX_LISTED_FILE_BYTES + 1)
    except OSError as exc:
        not_here = regular_only and isinstance(exc, NotRegularFileError)
        if not_here or is_missing_errno(exc):
            return False, None
        _warn_unread(path, name, what, exc)
        return True, None
    except ValueError as error:
        reraise_internal(error)
        # An embedded NUL names no file; os.path.isfile is False too.
        return False, None
    if len(raw) > MAX_LISTED_FILE_BYTES:
        cap = Cap(MAX_LISTED_FILE_BYTES, "byte", "file-directive")
        once = _once_key(path, what)
        outcome = f"skipped for {what}"
        warn_over_cap(log, cap, name, outcome, once=True, key=once)
        return True, None
    return True, raw


def _once_key(path: Path, what: str) -> str:
    return f"setup-cfg-file:{once_path(path)}\x00{what}"


def _warn_unread(path: Path, name: str, what: str, exc: Exception) -> None:
    """One ``file-unreadable`` ``WARNING:`` per *path* and *what*, per
    process, that the listed file *name* was not read for *what* (*exc*:
    outside the project, not UTF-8, or the file's own failure)."""
    warn_file_unreadable(log, exc, file=name, field=what, once=_once_key(path, what))


def read_listed_file(
    project_dir: Path, name: str, what: str
) -> tuple[bool, str | None]:
    """``(found, text)`` for the file *name* a directive lists, as
    :func:`_read_listed_bytes` reads it, its newlines read as setuptools
    reads them; one that is not UTF-8 is ``(True, None)``, warned alike."""
    found, raw = _read_listed_bytes(project_dir, name, what)
    if raw is None:
        return found, None
    try:
        return True, decode_text(raw)
    except UnicodeDecodeError as exc:
        _warn_unread(project_dir / name, name, what, exc)
        return True, None


def listed_file_readable(project_dir: Path, name: str, what: str) -> bool:
    """Whether a build backend may read the file *name* (a dynamic
    version's source) for *what*: missing (the backend reports that), or
    inside *project_dir*, a regular file and within
    :data:`MAX_LISTED_FILE_BYTES` (:func:`_read_listed_bytes`, which warns
    otherwise). Its encoding is the backend's to read (PEP 263)."""
    found, raw = _read_listed_bytes(project_dir, name, what)
    return not found or raw is not None


def _listed_names(listed: str) -> list[str]:
    """The files *listed* after ``file:``, comma-separated, a blank entry
    left out."""
    return [name for name in (part.strip() for part in listed.split(",")) if name]


def resolve_version_files(
    names: Sequence[str],
    project_dir: Path,
    what: str,
    takes: Callable[[str], str | None],
) -> tuple[str | None, str | None]:
    """``(version, provenance)`` of the text of the files *names*, joined
    with ``\\n`` as setuptools joins them, read for *what*: what *takes*
    makes of it, stripped, ``None`` where the build fails on it (more than a
    version, a comment, a byte-order mark). Credited to the file that holds
    it. A missing file is left out, silently, one not read warned of.

    A file listed again is read once. Joined texts longer than
    :data:`MAX_LISTED_FILE_BYTES` characters are not built and are no version,
    with one ``WARNING:``."""
    texts = {
        name: read_listed_file(project_dir, name, what)[1] or ""
        for name in dict.fromkeys(names)
    }
    if sum(len(texts[name]) + 1 for name in names) > MAX_LISTED_FILE_BYTES + 1:
        cap = Cap(MAX_LISTED_FILE_BYTES, "character", "file-directive")
        first = names[0]
        once = _once_key(project_dir / first, what)
        outcome = f"skipped for {what}"
        warn_over_cap(log, cap, first, outcome, once=True, key=once)
        return None, None
    version = takes("\n".join(texts[name] for name in names).strip())
    if version is None:
        return None, None
    stating = next(name for name in names if texts[name].strip())
    source = directive_source(stating, "file_directive", None, project_dir)
    return version, source


def _version_as_written(text: str) -> str | None:
    """*text*, the version ``setup.cfg``'s ``file:`` reads, which setuptools
    takes only when it is PEP 440 as written; the placeholder ``UNKNOWN`` as
    itself, for the caller to hold as none."""
    if parse_version(text) is None and not is_placeholder_word("version", text):
        return None
    return text


def resolve_attr_directive(
    value: str, project_dir: Path, what: str, package_dirs: PackageDirs
) -> tuple[str | None, str | None]:
    """Resolve an ``attr:`` directive, read for *what*, as setuptools does
    without an import (:mod:`pitloom.extract.project._static_module`): the
    module is the first file found in *package_dirs*, those of the project
    (:mod:`pitloom.extract.project._package_dir`; none when it cannot be
    told), then, for a module that is imported, in the project itself, where
    a package comes before a module of its name; opened as
    :func:`read_listed_file` opens one (inside *project_dir* only, capped,
    warned when present but not read); a directory of its name is not it."""
    module, _, attr_name = value.strip().rpartition(".")
    names = [n for table in package_dirs.tables for n in module_files(module, table)]
    if package_dirs.imported:
        names += reversed(list(module_files(module, {})))
    for name in names:
        found, raw = _read_listed_bytes(project_dir, name, what, regular_only=True)
        if not found:
            continue
        if raw is None:
            break
        read = partial(static_version, raw, name, attr_name)
        version = _module_version(read, name, attr_name, project_dir / name, what)
        if version is None:
            break
        source = directive_source(name, "attr_directive", attr_name, project_dir)
        return version, source
    return None, None


def _module_version(
    read: Callable[[], str | None], name: str, attr_name: str, path: Path, what: str
) -> str | None:
    """The version that *read*
    (:func:`~pitloom.extract.project._static_module.static_version` or
    :func:`~pitloom.extract.project._static_module.sole_version`) finds in the
    module *path* (*name* as written) as *attr_name*, for *what*. A module
    over a limit of the parser, or a version over
    :data:`~pitloom.extract.project._static_module.MAX_ATTR_VERSION_CHARS`, is
    skipped with one ``WARNING:`` per file and process; one that is no Python
    silently, as one with no such literal."""
    try:
        return read()
    except VersionTooLongError:
        cap = Cap(MAX_ATTR_VERSION_CHARS, "character", "attr-version")
        outcome = f"{attr_name} skipped for {what}"
        warn_over_cap(log, cap, name, outcome, once=True, key=_once_key(path, what))
        return None
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        reraise_internal(exc)
        limit = python_limit(exc)
    if limit is not None:
        relay_coded_warning(
            log,
            CodedValueError(
                METADATA_MALFORMED, line=PYTHON_LIMIT_LINE, file=name, failure=limit
            ),
            quiet=False,
            once=f"attr-module:{once_path(path)}",
        )
    return None


def read_static_version(
    project_dir: Path,
    name: str,
    attr_name: str,
    what: str,
    read: Callable[[bytes, str, str], str | None] = static_version,
) -> tuple[str | None, str | None]:
    """``(version, provenance)`` that the module file *name* assigns to
    *attr_name*, read for *what* by *read*, as :func:`resolve_attr_directive`
    reads one by default; ``(None, None)`` for none, or no such file."""
    _, raw = _read_listed_bytes(project_dir, name, what, regular_only=True)
    if raw is None:
        return None, None
    found = partial(read, raw, name, attr_name)
    version = _module_version(found, name, attr_name, project_dir / name, what)
    if version is None:
        return None, None
    return version, directive_source(name, "dynamic_extraction", attr_name, project_dir)


#: Each way a version is read from a project file -> the method class and
#: technique of its claim (``None``: ``read``, not written).
_VERSION_READS: dict[str, tuple[cm.MethodClass | None, str]] = {
    "attr_directive": (cm.PARSED, cm.TECHNIQUE_MODULE_ATTRIBUTE),
    "dynamic_extraction": (cm.PARSED, cm.TECHNIQUE_MODULE_ATTRIBUTE),
    "file_directive": (None, cm.TECHNIQUE_FILE_DIRECTIVE),
}


def project_file_source(
    label: str, project_dir: Path | None, location: str | None = None
) -> cm.SourceRef:
    """The source a claim names the project file *label* by
    (``package-file``, at *location*): the label in NFC, with the name as
    its directory lists it when that differs
    (:func:`pitloom.core.source_path.label_names`); as given when
    *project_dir* is not known."""
    names = SourceNames(label)
    if project_dir is not None:
        names = label_names(label, project_dir / label, project_dir)
    return cm.SourceRef(
        label=names.label,
        kind=cm.KIND_PACKAGE_FILE,
        location=location,
        listed=names.listed,
    )


def version_file_claim(
    name: str,
    method: str,
    location: str | None = None,
    project_dir: Path | None = None,
) -> cm.Claim:
    """The claim that the project file *name* states the version at
    *location* (the attribute, ``__version__``; ``None`` for a whole
    file), read by the old *method* (``attr_directive``,
    ``dynamic_extraction``, ``file_directive``). *name* is project-relative
    in POSIX form, or its base name when written absolute
    (:func:`~pitloom.core.project.project_relative_or_fallback`); named as
    :func:`project_file_source` names a file of *project_dir*."""
    path = Path(name)
    label = project_relative_or_fallback(posixpath.normpath(path.as_posix()), path.name)
    method_class, technique = _VERSION_READS[method]
    return cm.Claim(
        field="version",
        source=project_file_source(label, project_dir, location),
        asserter=cm.ORIGINATOR,
        method=method_class,
        technique=technique,
        basis=cm.DECLARED,
    )


def directive_source(
    name: str,
    method: str,
    location: str | None = None,
    project_dir: Path | None = None,
) -> str:
    """The provenance of a version read by *method* from the file *name*,
    inside *project_dir*: :func:`version_file_claim` in the claim form."""
    return claims_entry(version_file_claim(name, method, location, project_dir))


def _resolve_cfg_version(
    raw: str,
    project_dir: Path,
    cfg: configparser.RawConfigParser | None = None,
) -> tuple[str | None, str | None]:
    """Resolve a version string from ``setup.cfg``, handling directives.

    Supports:
    * Literal values: ``version = 1.2.3``
    * File directive: ``version = file: VERSION``
    * Attr directive (no import): ``version = attr: package.__version__``,
      the package where ``setup.py`` and *cfg*, the parsed ``setup.cfg``,
      put it
    """
    if not raw:
        return None, None

    m = _DIRECTIVE_RE.match(raw)
    if not m:
        return raw, stated_claim_entry(
            "version", origin_source(FieldOrigin("setup.cfg", "metadata.version"))
        )

    directive, value = m.group(1), m.group(2).strip()
    if directive == "file":
        return resolve_version_files(
            _listed_names(value),
            project_dir,
            "setup.cfg metadata.version",
            _version_as_written,
        )
    # _DIRECTIVE_RE only captures "file" or "attr" in this group, so
    # "attr" is the only remaining case.
    return resolve_attr_directive(
        value,
        project_dir,
        "setup.cfg metadata.version",
        setup_files_package_dirs(
            project_dir, cfg or configparser.ConfigParser(interpolation=None)
        ),
    )


def _resolve_cfg_file_directive(raw: str, project_dir: Path, field: str) -> str | None:
    """*raw*, or for ``file: a.txt, b.txt`` the text of each listed file,
    joined with ``\n`` (setuptools' ``read_files``); the list may be wrapped
    across lines, and a blank entry is left out. A listed file that does not
    exist is skipped, and when none exists the list itself is returned as a
    filename hint. One that exists but cannot be read is skipped with one
    ``WARNING:`` naming it and the setup.cfg *field*
    (:func:`read_listed_file`); ``None`` when nothing was read."""
    if not raw:
        return None
    m = _DIRECTIVE_RE.match(raw)
    if not (m and m.group(1) == "file"):
        return raw
    names = _listed_names(m.group(2))
    texts: list[str] = []
    found = False
    for name in names:
        exists, text = read_listed_file(project_dir, name, f"setup.cfg {field}")
        found = found or exists
        if text is not None:
            texts.append(text)
    if texts:
        return "\n".join(texts)
    return None if found or not names else ", ".join(names)


def cfg_description(raw: str, project_dir: Path) -> str | None:
    """*raw*, the ``description`` of ``setup.cfg``, or for ``file: a.txt,
    b.txt`` the first line of their text, all that a build writes of it;
    ``None`` for no text. A file listed again is read once. One that is not
    there has one ``WARNING:`` per process."""
    match = _DIRECTIVE_RE.match(raw)
    if not (match and match.group(1) == "file"):
        return raw or None
    what = "setup.cfg metadata.description"
    line: str | None = None
    for name in dict.fromkeys(_listed_names(match.group(2))):
        exists, text = read_listed_file(project_dir, name, what)
        # of the joined text: that of the first file that is not blank
        line = line or (text or "").strip().partition("\n")[0].strip() or None
        if not exists:
            emit(
                log,
                METADATA_INVALID,
                logging.WARNING,
                line=LISTED_NOT_FOUND_LINE,
                once=_once_key(project_dir / name, what),
                file=name,
                field=what,
            )
    return line
