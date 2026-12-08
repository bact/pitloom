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
as the wheel route compares versions), the ``Tag`` lines as one compressed
tag set (each part's values sorted and joined by ``.``). Metadata that
cannot give one (missing, malformed, tags that are no compressed set, a
value that would make a path or a second line) gives ``None``; the caller
writes :data:`WHEEL_KIND` instead.

An sdist is named alike by the PEP 625 file name its own metadata gives
(:func:`canonical_sdist_name`, ``{distribution}-{version}.tar.gz``), else
:data:`SDIST_KIND`.

See also: :mod:`pitloom.core.wheel_dist_info` (the wheel's own
``.dist-info`` and the bounded reader of its headers).
"""

from __future__ import annotations

import email.parser
import itertools
import re
import zipfile
from collections.abc import Iterable, Sequence
from typing import Final

from packaging.utils import canonicalize_name

from pitloom.core.pep440 import parse_version
from pitloom.core.wheel_dist_info import (
    HeaderBlockOverCap,
    read_header_block,
    read_metadata_headers,
    refuse_unreadable,
    top_level_dist_infos,
)

__all__ = [
    "SDIST_KIND",
    "WHEEL_KIND",
    "canonical_sdist_name",
    "canonical_wheel_name",
    "wheel_canonical_name",
]

#: The container of a wheel whose metadata gives no canonical name.
WHEEL_KIND: Final = "wheel"
#: The container of an sdist whose metadata gives no canonical name.
SDIST_KIND: Final = "sdist"

#: A project name (PEP 508), checked before it is canonicalised.
_NAME: Final = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]{0,198}[A-Za-z0-9])?")
#: One part of a tag (``cp313``, ``abi3``, ``manylinux_2_17_x86_64``).
_TAG_PART: Final = re.compile(r"[a-z0-9_]{1,100}")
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
        parts.append((split[0], split[1], split[2]))
    columns = [sorted({p[i] for p in parts}) for i in range(3)]
    if set(itertools.product(*columns)) != set(parts):
        return None
    return "-".join(".".join(column) for column in columns)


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
    name canonical (PEP 503) with ``-`` as ``_``, the version normalised;
    ``None`` when either is missing or no such value."""
    if name is None or version is None or _NAME.fullmatch(name.strip()) is None:
        return None
    parsed = parse_version(version.strip())
    if parsed is None:
        return None
    return [canonicalize_name(name.strip()).replace("-", "_"), str(parsed)]


def canonical_sdist_name(name: str | None, version: str | None) -> str | None:
    """The PEP 625 file name of an sdist whose metadata states *name* and
    *version* (``{distribution}-{version}.tar.gz``); ``None`` when they
    cannot give one."""
    stem = _stem(name, version)
    if stem is None:
        return None
    return "-".join(stem) + ".tar.gz"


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
    gives none. Says nothing: the wheel's own reader says what is wrong.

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
        metadata.get("Name"), metadata.get("Version"), lines[:-1], build
    )
