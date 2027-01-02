# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The canonical file name of a wheel or an sdist, rebuilt from its own
metadata.

A wheel is named in an SBOM (the ``Container`` of what it holds) by the
PEP 427 file name its ``METADATA`` (``Name``, ``Version``) and ``WHEEL``
(``Tag``, ``Build``) give, never by the file name it was given: a renamed
wheel gives the same SBOM. ``{distribution}-{version}(-{build})?-{python}-
{abi}-{platform}.whl``: the name canonical (PEP 503) with ``-`` as ``_``,
the version normalised (PEP 440, :func:`pitloom.core.pep440.parse_version`,
as the wheel route compares versions; ASCII only, which ``packaging``
before 26 does not ensure), the ``Tag`` lines as one compressed tag set
(lower-case, as ``packaging`` reads a tag; each part's values sorted and
joined by ``.``). Metadata that cannot give one (missing, malformed, tags
that are no compressed set, a value that would make a path or a second
line) gives ``None``; the caller writes :data:`WHEEL_KIND` instead.

An sdist is named alike by the PEP 625 file name its own metadata gives
(:func:`canonical_sdist_name`, ``{distribution}-{version}.tar.gz``, or with the
suffix the file has), else :data:`SDIST_KIND`.

See also: :mod:`pitloom.core.wheel_dist_info` (the wheel's own
``.dist-info`` and the bounded reader of its headers).
"""

from __future__ import annotations

import email.parser
import itertools
import re
import zipfile
from collections.abc import Iterable, Sequence
from typing import Final, NamedTuple

from packaging.utils import canonicalize_name
from packaging.version import Version

from pitloom.core.document import stated_name
from pitloom.core.pep440 import parse_version
from pitloom.core.project import sdist_extension
from pitloom.core.wheel_dist_info import (
    HeaderBlockOverCap,
    read_header_block,
    refuse_unreadable,
    top_level_dist_infos,
)
from pitloom.core.wheel_metadata import read_metadata_headers

__all__ = [
    "SDIST_KIND",
    "MAX_WHEEL_NAME_CHARS",
    "WHEEL_KIND",
    "canonical_sdist_name",
    "canonical_wheel_name",
    "same_sdist_name",
    "same_wheel_name",
    "wheel_canonical_name",
]

#: The container of a wheel whose metadata gives no canonical name.
WHEEL_KIND: Final = "wheel"
#: The container of an sdist whose metadata gives no canonical name.
SDIST_KIND: Final = "sdist"
#: The longest canonical name written as a container (a file name of most
#: file systems); a longer one is not written: the caller writes
#: :data:`WHEEL_KIND` and says so.
MAX_WHEEL_NAME_CHARS: Final = 255

#: A project name (PEP 508), checked before it is canonicalised.
_NAME: Final = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]{0,198}[A-Za-z0-9])?")
#: One part of a tag (``cp313``, ``abi3``, ``manylinux_2_17_x86_64``), in
#: either case (ASCII only: ``str.lower`` maps the Kelvin sign to ``k``).
_TAG_PART: Final = re.compile(r"[A-Za-z0-9_]{1,100}")
#: A build tag: a digit, then word characters.
_BUILD: Final = re.compile(r"[0-9][A-Za-z0-9_]{0,40}")
#: The most ``Tag`` lines read: more names no compressed set worth writing.
_MAX_TAGS: Final = 256


def _compressed(tags: Sequence[str]) -> str | None:
    """The compressed tag set of *tags* (``py3-none-any``), or ``None``
    when one is not a three-part tag or together they are not the product
    of their parts, which a compressed set must be."""
    if not tags or len(tags) > _MAX_TAGS:
        return None
    parts: list[tuple[str, str, str]] = []
    for tag in tags:
        split = tag.strip().split("-")
        if len(split) != 3 or not all(_TAG_PART.fullmatch(p) for p in split):
            return None
        parts.append((split[0].lower(), split[1].lower(), split[2].lower()))
    columns = [sorted({p[i] for p in parts}) for i in range(3)]
    # The parts are the product of the columns exactly when there are as
    # many distinct parts as the product has: decided by counting, never
    # by building the product (cubic in the tags a WHEEL lists).
    if len(columns[0]) * len(columns[1]) * len(columns[2]) != len(set(parts)):
        return None
    return "-".join(".".join(column) for column in columns)


class _NameParts(NamedTuple):
    """The parts of a wheel file name compared."""

    name: str  # canonical (PEP 503)
    version: Version  # compared as PEP 440 compares versions
    build: tuple[int, str] | None  # as PEP 427 sorts it: ``01`` is ``1``
    tags: frozenset[tuple[str, ...]]  # lower-case, as packaging reads a tag


def _build_key(build: str) -> tuple[int, str] | None:
    """The build tag *build* as PEP 427 sorts it, its leading number and
    the rest, or ``None`` when it is not one."""
    if _BUILD.fullmatch(build) is None:
        return None
    digits = len(build) - len(build.lstrip("0123456789"))
    return int(build[:digits]), build[digits:]


def _name_parts(file_name: str) -> _NameParts | None:
    """The parts of the PEP 427 file name *file_name*, or ``None`` where it
    is not one, not ASCII (``str.lower`` maps the Kelvin sign to ``k``) or
    its compressed tag set names more than :data:`_MAX_TAGS` tags."""
    if not file_name.endswith(".whl") or not file_name.isascii():
        return None
    parts = file_name[: -len(".whl")].split("-")
    build: tuple[int, str] | None = None
    if len(parts) == 6:
        build = _build_key(parts.pop(2))
        if build is None:
            return None
    if len(parts) != 5 or _NAME.fullmatch(parts[0]) is None:
        return None
    version = parse_version(parts[1])
    columns = [part.lower().split(".") for part in parts[2:]]
    if (
        version is None
        or len(columns[0]) * len(columns[1]) * len(columns[2]) > _MAX_TAGS
    ):
        return None
    tags = frozenset(itertools.product(*columns))
    return _NameParts(canonicalize_name(parts[0]), version, build, tags)


def same_wheel_name(given: str, canonical: str) -> bool:
    """Whether the file name *given* names the wheel *canonical* names, as
    the ecosystem compares them: the same PEP 503 name, PEP 440 version,
    build tag (PEP 427: number, then the rest) and set of tags, compared
    lower-case (``a.b`` and ``b.a`` compress one set)."""
    found = _name_parts(given)
    if found is None:
        return False
    return found == _name_parts(canonical)


def same_sdist_name(given: str, canonical: str) -> bool:
    """Whether the file name *given* names the sdist *canonical* names
    (``{name}-{version}.tar.gz``), as the ecosystem compares them: the same
    PEP 503 name and PEP 440 version, whatever the archive's suffix
    (:func:`~pitloom.core.project.sdist_extension`: ``.tgz`` is ``.tar.gz``
    too)."""
    found = _sdist_parts(given)
    if found is None:
        return False
    return found == _sdist_parts(canonical)


def _sdist_parts(file_name: str) -> tuple[str, Version] | None:
    """The name (PEP 503) and version (PEP 440) of the sdist file name
    *file_name*, or ``None`` where it is not one or not ASCII; the suffix
    in any case, as :func:`pitloom.core.project.is_sdist_archive` reads it."""
    if not file_name.isascii():
        return None
    suffix = sdist_extension(file_name)
    if suffix is None:
        return None
    name, _, version = file_name[: -len(suffix)].rpartition("-")
    parsed = parse_version(version)
    if _NAME.fullmatch(name) is None or parsed is None:
        return None
    return canonicalize_name(name), parsed


def _ascii_version(version: str) -> str | None:
    """The normalised PEP 440 *version*, or ``None`` when it does not
    parse or its normal form is not ASCII (``1.0+\u017f``, which a
    ``packaging`` release before 26 accepts)."""
    parsed = parse_version(version.strip())
    if parsed is None:
        return None
    text = str(parsed)
    if not text.isascii():
        return None
    return text


def canonical_wheel_name(
    name: str | None,
    version: str | None,
    tags: Sequence[str],
    build: str | None = None,
) -> str | None:
    """The PEP 427 file name of a wheel whose ``METADATA`` states *name*
    and *version*, and whose ``WHEEL`` states the ``Tag`` lines *tags* and
    the ``Build`` *build* (``None``: none); ``None`` when they cannot give
    one (see the module)."""
    stem = _stem(name, version)
    tag_set = _compressed(tags)
    if stem is None or tag_set is None:
        return None
    if build is not None:
        if _BUILD.fullmatch(build.strip()) is None:
            return None
        stem.append(build.strip())
    return "-".join([*stem, tag_set]) + ".whl"


def _stem(name: str | None, version: str | None) -> list[str] | None:
    """The distribution and version parts of a canonical file name: the
    name canonical (PEP 503) with ``-`` as ``_``, the version normalised
    (:func:`_ascii_version`); ``None`` when either is missing or no such
    value."""
    if name is None or version is None or _NAME.fullmatch(name.strip()) is None:
        return None
    parsed = _ascii_version(version)
    if parsed is None:
        return None
    return [canonicalize_name(name.strip()).replace("-", "_"), parsed]


def canonical_sdist_name(
    name: str | None, version: str | None, archive: str = ""
) -> str | None:
    """The PEP 625 file name of an sdist whose metadata states *name* and
    *version* (``{distribution}-{version}.tar.gz``), with the suffix of the
    file name *archive* where that is another one of an sdist (``.zip``,
    ``.tgz``); ``None`` when they cannot give one."""
    stem = _stem(name, version)
    if stem is None:
        return None
    return "-".join(stem) + (sdist_extension(archive) or ".tar.gz")


def _wheel_headers(
    zf: zipfile.ZipFile, info: zipfile.ZipInfo, archive: str
) -> list[str] | None:
    """The ``Tag`` lines of the ``WHEEL`` member *info*, its ``Build``
    last (``""`` for none); ``None`` when its headers are over the cap.

    Raises:
        WheelRefused: The member cannot be read.
    """
    try:
        with refuse_unreadable(archive, info.orig_filename), zf.open(info) as member:
            block = read_header_block(member)
    except HeaderBlockOverCap:
        return None
    headers = email.parser.HeaderParser().parsestr(block.decode("utf-8", "replace"))
    return [*headers.get_all("Tag", []), headers.get("Build", "")]


def wheel_canonical_name(
    zf: zipfile.ZipFile,
    members: Iterable[tuple[str, zipfile.ZipInfo]],
    archive: str,
) -> str | None:
    """The canonical file name (:func:`canonical_wheel_name`) of the wheel
    open as *zf*, its members *members* (install-location name and
    ``ZipInfo``) and file name *archive* (for its messages only), from the
    ``METADATA`` and ``WHEEL`` of its one top-level ``.dist-info``; ``None``
    with none or several (the file name would decide), or metadata that
    gives none (a ``Name`` of ``UNKNOWN`` is no name). Says nothing: the
    wheel's own reader says what is wrong.

    Raises:
        WheelRefused: A member cannot be read.
    """
    listed = list(members)
    own = top_level_dist_infos(name for name, _ in listed)
    if len(own) != 1:
        return None
    (prefix,) = own
    metadata = read_metadata_headers(zf, listed, prefix, archive, report=False)
    wheel = None
    for name, info in listed:
        if name == f"{prefix}WHEEL":
            wheel = info
    if metadata is None or wheel is None:
        return None
    lines = _wheel_headers(zf, wheel, archive)
    if lines is None:
        return None
    build = lines[-1] or None
    return canonical_wheel_name(
        stated_name(metadata.get("Name")), metadata.get("Version"), lines[:-1], build
    )
