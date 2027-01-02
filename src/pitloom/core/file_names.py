# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Keeping an SBOM file name a name, not a path: ``is_plain_file_name``
(shared by ``sbom-basename`` and the embed), ``checked_sbom_base`` and
``sbom_base_name`` (drop a stray ``.spdx3.json``), ``escape_file_name_part`` and
``default_sbom_basename`` (the default name, for the CLI, the hook and the
embed).
"""

from __future__ import annotations

import logging
import re
import unicodedata

from packaging.utils import InvalidName, canonicalize_name

from pitloom.core.pep440 import parse_version
from pitloom.core.sbom_extension import SPDX3_JSONLD_EXTENSION
from pitloom.core.untrusted_text import DISPLAY_CONTROLS
from pitloom.core.url_masking import holds_url_credentials, sanitize_url
from pitloom.messages import emit
from pitloom.messages.config import ConfigPlace, Parameter, invalid_value
from pitloom.messages.options import SBOM_NAME_INVALID

log = logging.getLogger(__name__)

#: Where ``sbom-basename`` sits in a configuration file, which names it in
#: a message by config and by every consumer, so one value warns once.
CONFIG_BASENAME_PLACE = ConfigPlace("tool.pitloom", "sbom-basename")

#: A path separator (either platform), a Windows drive or alternate-data-
#: stream colon, NUL, or a character Win32 refuses in a file name (a
#: wildcard, a quote, a redirection or a pipe).
_NOT_IN_A_FILE_NAME = frozenset({"/", "\\", ":", "\x00", '"', "<", ">", "|", "?", "*"})

#: Names Windows opens as a device whatever follows the first dot
#: (``con.spdx3.json`` is the console).
_WINDOWS_DEVICES = frozenset(
    {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    | {f"{device}{n}" for device in ("COM", "LPT") for n in range(1, 10)}
)


def _is_unsafe_character(char: str) -> bool:
    """A character no file name may hold: a separator, colon or NUL, a
    control character (Unicode category ``C*``) or a display control."""
    return (
        char in _NOT_IN_A_FILE_NAME
        or char in DISPLAY_CONTROLS
        or unicodedata.category(char).startswith("C")
    )


def is_plain_file_name(name: str) -> bool:
    """Whether *name* (surrounding whitespace ignored) is a non-empty file
    name that cannot name another directory or a device, on any platform:
    no separator, colon, NUL, ``"<>|?*``, control or display-control
    character; not ``.``/``..``; not
    ending in a dot (Windows drops it); not a Windows device name (``CON``,
    ``NUL``, ``COM1``... with or without an extension)."""
    clean = name.strip()
    return (
        bool(clean)
        and clean not in (".", "..")
        and not clean.endswith(".")
        and not any(map(_is_unsafe_character, clean))
        and clean.split(".", 1)[0].rstrip().upper() not in _WINDOWS_DEVICES
    )


def bare_sbom_base(value: str) -> str:
    """*value* trimmed of surrounding whitespace and of every trailing
    ``.spdx3.json`` (any case), so that trimming the result again changes
    nothing: what :func:`sbom_base_name` returns, without its check or its
    ``WARNING:``."""
    clean = value.strip()
    while clean.lower().endswith(SPDX3_JSONLD_EXTENSION):
        clean = clean[: -len(SPDX3_JSONLD_EXTENSION)].strip()
    return clean


def checked_sbom_base(value: str, where: ConfigPlace | Parameter) -> str:
    """:func:`bare_sbom_base` of *value*, checked and said nowhere: for a
    value that is read before it is known to name a file. The caller that
    names the file with it says so (:func:`warn_not_bare`).

    Raises:
        ValueError: what is left is not a plain file name (nothing, ``.``,
            ``..``, a path): the extension was all that named the file
            (a :class:`~pitloom.messages.CodedValueError`).
    """
    base = bare_sbom_base(value)
    if base == value:
        return value
    if not is_plain_file_name(base):
        raise invalid_value(where, "bare-file-name", got=value)
    return base


def sbom_base_name(value: str, where: ConfigPlace | Parameter) -> str:
    """*value*, a base name (``sbom-basename``/``--sbom-basename``) that
    names the file written now, without a trailing ``.spdx3.json`` (any
    case), which every writer appends itself, nor surrounding whitespace.
    A value that has either is announced with one ``WARNING:`` naming
    *where*, however often the same value is read in a run.
    *where* is the stage (``sbom-name-invalid``'s line, and the code of a
    refusal): a :class:`~pitloom.messages.config.ConfigPlace`
    (a configuration file) or a :class:`~pitloom.messages.config.Parameter`
    (a library caller's value, or ``--sbom-basename``).

    Raises:
        ValueError: as :func:`checked_sbom_base`.
    """
    base = checked_sbom_base(value, where)
    if base != value:
        warn_not_bare(where, value)
    return base


def warn_not_bare(where: ConfigPlace | Parameter, value: str) -> None:
    """The one ``WARNING:`` (``sbom-name-invalid``) per stage and value of
    a run that *value*, given at *where*, is used as its
    :func:`bare_sbom_base`: a configuration file's place, or an option's or
    a parameter's name."""
    base = bare_sbom_base(value)
    once = f"{where.text if isinstance(where, ConfigPlace) else where.name} {value!r}"
    if isinstance(where, ConfigPlace):
        emit(
            log,
            SBOM_NAME_INVALID,
            logging.WARNING,
            once=once,
            config_key=where,
            got=value,
            base_name=base,
        )
    else:
        emit(
            log,
            SBOM_NAME_INVALID,
            logging.WARNING,
            once=once,
            option=where.name,
            got=value,
            base_name=base,
        )


def sbom_file_name(
    sbom_basename: str, where: ConfigPlace | Parameter = CONFIG_BASENAME_PLACE
) -> str:
    """The SBOM file name for *sbom_basename*: :func:`sbom_base_name` plus
    ``.spdx3.json``. The one place a base name becomes a file name, so a
    config built in code (never parsed) cannot double the extension.

    Raises:
        ValueError: as :func:`sbom_base_name`.
    """
    return f"{sbom_base_name(sbom_basename, where)}{SPDX3_JSONLD_EXTENSION}"


def escape_file_name_part(part: str) -> str:
    """*part* (a project name or version) with each character that is unsafe
    in a file name replaced by ``_``: a control character (Unicode category
    ``C*``: ESC, newline, DEL, C1, format characters), a code point of
    :data:`~pitloom.core.untrusted_text.DISPLAY_CONTROLS`, whitespace, and
    what :func:`is_plain_file_name` refuses (a separator, a colon,
    ``"<>|?*``). Every
    other character stays, ``-``, ``+`` and ``.`` included, so a name that is
    already safe is unchanged."""
    return "".join(
        "_" if _is_unsafe_character(char) or char.isspace() else char for char in part
    )


def holds_no_credential(part: str | None) -> bool:
    """Whether *part*, a name or version (``None``: none), holds no
    credential (:func:`~pitloom.core.url_masking.holds_url_credentials`, or
    masked by :func:`~pitloom.core.url_masking.sanitize_url`), so
    a file may be named by it: replacing its unsafe characters would leave
    the password readable, in a form no check finds."""
    if part is None:
        return True
    return sanitize_url(part) == part and not holds_url_credentials(part, embedded=True)


def _file_name_part_of_project(name: str) -> str:
    """The project name *name* as the file name of its wheel writes it:
    lowercase, each run of ``-``, ``_`` and ``.`` one ``_``. One that is no valid
    project name is only escaped (:func:`escape_file_name_part`)."""
    escaped = escape_file_name_part(name)
    try:
        canonical = canonicalize_name(name, validate=True)
    except InvalidName:
        return escaped
    return canonical.replace("-", "_") if escaped == name else escaped


def _file_name_part_of_version(version: str) -> str:
    """The project version *version* as a wheel's file name writes it: in the
    normal form of PEP 440 (``1.0-RC1``: ``1.0rc1``). One that is no such
    version is only escaped (:func:`escape_file_name_part`)."""
    escaped = escape_file_name_part(version)
    parsed = parse_version(version) if escaped == version else None
    return escaped if parsed is None else escape_file_name_part(str(parsed))


def default_sbom_basename(name: str | None, version: str | None) -> str:
    """The default SBOM base name of a project: ``<name>-<version>``, or
    ``<name>`` without a version, each as in the file name of the project's
    wheel (``My-Project`` ``1.0-RC1``: ``my_project-1.0rc1``), or through
    :func:`escape_file_name_part`; ``sbom`` for a missing name, one that
    holds a credential (:func:`holds_no_credential`) is missing, and ``sbom``
    alone when the result would not be a plain file name (``con``)."""
    name = name if holds_no_credential(name) else None
    version = version if holds_no_credential(version) else None
    parts = [_file_name_part_of_project(name or "sbom")]
    if version:
        parts.append(_file_name_part_of_version(version))
    base = "-".join(parts)
    return base if is_plain_file_name(f"{base}{SPDX3_JSONLD_EXTENSION}") else "sbom"


def sbom_name_key(name: str) -> str:
    """What the SBOM file *name* has in common with each other spelling of it:
    letter case and the separators ``-``, ``_`` and ``.`` do not count, as they
    do not in a project name."""
    return re.sub(r"[-_.]+", "-", name.casefold())


__all__ = [
    "CONFIG_BASENAME_PLACE",
    "bare_sbom_base",
    "checked_sbom_base",
    "default_sbom_basename",
    "escape_file_name_part",
    "holds_no_credential",
    "is_plain_file_name",
    "sbom_base_name",
    "sbom_file_name",
    "sbom_name_key",
    "warn_not_bare",
]
