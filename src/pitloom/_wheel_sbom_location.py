# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Locate an SBOM already embedded in a built wheel (PEP 770,
``.dist-info/sboms/``) -- read-only, format-neutral.

Shared by every command that needs to find where a wheel's SBOM lives,
not just the ones that write one: :func:`pitloom._embed_wheel.embed_sbom_in_wheel`
uses :func:`find_dist_info_prefix` to plant a *new* entry; `verify-wheel`/
`validate-wheel` (`pitloom.cli.commands.verify_wheel`/`validate_wheel`) use
:func:`find_embedded_sbom` to read an *existing* one. See also
:mod:`pitloom._sbom_format` for format detection once an entry's bytes are
in hand.
"""

from __future__ import annotations

import dataclasses
import email.message
import logging
import os
import zipfile
from pathlib import Path
from typing import Final

from pitloom.core.given_file import json_values_cap
from pitloom.core.wheel_dist_info import (
    open_wheel_zip,
    refuse_unreadable,
    resolve_own_dist_info,
    wheel_members,
)
from pitloom.core.wheel_metadata import read_metadata_headers
from pitloom.logging_config import configure_logging
from pitloom.messages.config import (
    Parameter,
    invalid_type,
    invalid_value,
    require_path_argument,
)
from pitloom.messages.files import Cap
from pitloom.messages.targets import refuse_empty_input
from pitloom.messages.wheel_sboms import wheel_sbom_ambiguous
from pitloom.messages.wheels import (
    DIST_INFO_NONE,
    refuse_archive_over_cap,
    refuse_dist_info,
    warn_dist_info,
)

log = logging.getLogger(__name__)

#: Largest member read whole, and the largest SBOM embedded (the ``RECORD`` has
#: its own, lower cap).
EMBEDDED_SBOM_MAX_BYTES: Final = 256 * 1024 * 1024
#: How many bytes of a member are read at once.
_PIECE: Final = 64 * 1024


def find_dist_info_prefix(
    zf: zipfile.ZipFile,
    wheel_path: Path,
    *,
    report: bool = False,
    members: list[tuple[str, zipfile.ZipInfo]] | None = None,
) -> str:
    """The wheel's own ``.dist-info`` prefix, as
    :func:`pitloom.core.wheel_dist_info.resolve_own_dist_info` selects it
    from :func:`~pitloom.core.wheel_dist_info.wheel_members` -- the member
    list :func:`pitloom.extract.wheel.read_wheel` selects from, so the two
    cannot name different directories for one wheel.

    *report* logs one ``WARNING:`` where the file name names no
    ``.dist-info`` of the wheel and another is used
    (``dist-info-conflict``); a caller that has
    already read the wheel (``read_wheel`` says so) leaves it off. *members*
    is the wheel's :func:`~pitloom.core.wheel_dist_info.wheel_members`, where
    the caller has them already.

    Raises:
        pitloom.messages.wheels.WheelRefused: The wheel has no top-level
            ``.dist-info`` (``dist-info-missing``), or several and not
            exactly one named by its file name (``dist-info-ambiguous``),
            or two members share a name or one holds a NUL
            (``wheel-invalid``).
    """
    if members is None:
        members = wheel_members(zf, wheel_path.name)
    choice = resolve_own_dist_info(wheel_path.name, [name for name, _ in members])
    if choice.prefix is not None:
        if report and choice.problem:
            warn_dist_info(log, wheel_path.name, choice.problem, chosen=choice.prefix)
        return choice.prefix
    raise refuse_dist_info(wheel_path.name, choice.problem or DIST_INFO_NONE)


def embedded_sbom_cap() -> Cap:
    """The cap of an embedded SBOM: on the read, and on what is embedded, so
    that Pitloom reads every SBOM it embeds."""
    return Cap(EMBEDDED_SBOM_MAX_BYTES, "byte", "embedded-SBOM-size")


def check_embedded_sbom_size(size: int, archive: str, member: str) -> None:
    """Refuse *member*, an SBOM of *size* bytes in the wheel *archive* or to be
    written there, over :func:`embedded_sbom_cap`."""
    cap = embedded_sbom_cap()
    if size > cap.limit:
        raise refuse_archive_over_cap(archive, cap, member=member)


def check_embedded_sbom(data: bytes, archive: str, member: str) -> None:
    """:func:`check_embedded_sbom_size` of *data*, the SBOM itself; refused also
    over :func:`~pitloom.core.given_file.json_values_cap`."""
    check_embedded_sbom_size(len(data), archive, member)
    if (cap := json_values_cap(data)) is not None:
        raise refuse_archive_over_cap(archive, cap, member=member)


def read_wheel_sbom(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> bytes:
    """:func:`read_wheel_member` of an SBOM, checked by
    :func:`check_embedded_sbom`."""
    data = read_wheel_member(zf, info)
    check_embedded_sbom(data, os.path.basename(zf.filename or ""), info.orig_filename)
    return data


def read_wheel_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> bytes:
    """Member *info*'s bytes, at most as many as the wheel's index states; an
    unreadable one, or one the index states over :data:`EMBEDDED_SBOM_MAX_BYTES`,
    refuses the wheel.

    Read a piece at a time: :mod:`zipfile` unpacks all of a member it is asked
    for whole, and only then cuts it to that size."""
    archive = os.path.basename(zf.filename or "")
    check_embedded_sbom_size(info.file_size, archive, info.orig_filename)
    with refuse_unreadable(archive, info.orig_filename), zf.open(info) as member:
        return b"".join(iter(lambda: member.read(_PIECE), b""))


@dataclasses.dataclass(frozen=True)
class EmbeddedSbomLocation:
    """A wheel's embedded SBOM, located under ``.dist-info/sboms/``."""

    arcname: str
    data: bytes


def name_version_from_email_message(
    msg: email.message.Message,
) -> tuple[str | None, str | None]:
    """Pull ``Name``/``Version`` out of an already-parsed METADATA message.

    The single source of truth for "what does the wheel declare as its own
    name/version" -- shared by :func:`read_wheel_name_version` below and by
    :func:`pitloom.extract.wheel._populate_identity`, so the two
    can't silently disagree on this specific extraction. Each header is as
    the wheel states it: whether the ``Name`` is one is
    :func:`pitloom.core.document.stated_name`'s to say (the legacy
    ``UNKNOWN`` is not), which every reader of it goes through --
    ``_populate_identity`` (the sentinel ``"unknown"`` is then
    `ProjectMetadata.name`), the SBOM cross-check
    (:func:`pitloom._sbom_format.compare_name_version`) and the default
    SBOM file name
    (:func:`pitloom._embed_wheel._derive_wheel_sbom_filename`).
    """
    return msg.get("Name"), msg.get("Version")


def read_wheel_name_version(
    zf: zipfile.ZipFile,
    dist_info: str,
    *,
    members: list[tuple[str, zipfile.ZipInfo]] | None = None,
    report: bool = True,
) -> tuple[str | None, str | None] | None:
    """Read ``Name``/``Version`` from *dist_info*'s ``METADATA`` entry.

    Returns ``None`` if the entry is absent, or its headers are over
    a cap (see :func:`pitloom.core.wheel_metadata.read_metadata_headers`:
    one ``WARNING:``, none with *report* false); either element may
    independently be ``None`` if the corresponding header is missing.

    Shared by :func:`pitloom._embed_wheel._derive_wheel_sbom_filename`
    (default-filename derivation) and `verify-wheel`'s name/version
    cross-check, so the two parses can't silently diverge.

    Raises:
        ValueError: The entry cannot be read (damaged, encrypted), two
            members of the wheel have one name, or a name holds a NUL.
    """
    archive = os.path.basename(zf.filename or "")
    if members is None:
        members = wheel_members(zf, archive)
    msg = read_metadata_headers(zf, members, dist_info, archive, report=report)
    return None if msg is None else name_version_from_email_message(msg)


def read_wheel_name_version_from_path(
    wheel_path: Path, *, report: bool = False
) -> tuple[str | None, str | None] | None:
    """Open *wheel_path*, resolve its ``.dist-info`` prefix, and read
    ``Name``/``Version`` from its ``METADATA`` entry -- the "just tell me
    the wheel's declared name/version" convenience both `verify-wheel`
    (`_check_one_wheel`) and `embed-wheel --verify`
    (`_warn_on_name_version_mismatch`) need, so the
    open/resolve-dist-info/read triplet isn't hand-copied at each call
    site. See :func:`read_wheel_name_version` for the lower-level,
    already-open-``ZipFile`` variant this wraps (used where a caller
    already has one open for another reason, e.g. `find_embedded_sbom`).
    *report* is :func:`find_dist_info_prefix`'s, and also says whether a
    ``METADATA`` that cannot be read is warned about: a caller that reports
    the wheel's identity itself leaves it off. ``None`` is a ``METADATA``
    not read: there is nothing to compare an SBOM with, and the reader has
    said why.
    """
    with open_wheel_zip(wheel_path) as zf:
        members = wheel_members(zf, wheel_path.name)
        dist_info = find_dist_info_prefix(
            zf, wheel_path, report=report, members=members
        )
        return read_wheel_name_version(zf, dist_info, members=members, report=report)


def find_embedded_sbom(
    wheel_path: Path, sbom_filename: str | None = None
) -> EmbeddedSbomLocation | None:
    """Locate the SBOM embedded in *wheel_path* under ``.dist-info/sboms/``.

    Format-neutral: only checks the PEP 770 packaging location, not the
    embedded file's content. Returns ``None`` when nothing is found
    (*sbom_filename* given but absent, or no ``sboms/`` entries at all).

    Raises:
        ValueError: The wheel's *content* is bad -- refused as a whole
            (:class:`~pitloom.core.wheel_dist_info.WheelRefused`: not a ZIP
            archive, a member that cannot be read, a duplicate or NUL name),
            missing/ambiguous ``.dist-info`` (see :func:`find_dist_info_prefix`),
            or *sbom_filename* is unset and more than one file exists
            under ``sboms/`` (``wheel-sbom-ambiguous``: the caller must
            name one), or it is given as empty (``option-invalid``).
        OSError: An *environment* problem reading *wheel_path* (missing
            file, permission denied, a transient I/O error) -- kept as
            its own exception type rather than folded into ``ValueError``
            (see :func:`pitloom.core.wheel_dist_info.open_wheel_zip`), so a
            caller can distinguish "this wheel is bad" from "try again."
    """
    configure_logging()
    require_path_argument(wheel_path, "wheel_path")
    refuse_empty_input(wheel_path, "wheel file")
    if sbom_filename is not None and not isinstance(sbom_filename, str):
        raise invalid_type(Parameter("sbom_filename"), "file-name", sbom_filename)
    if sbom_filename == "":
        # Never read as "no name given": an empty option, as
        # --sbom-filename '' is.
        raise invalid_value(Parameter("sbom_filename"), "non-empty", got="")
    with open_wheel_zip(wheel_path) as zf:
        listed = wheel_members(zf, wheel_path.name)
        dist_info = find_dist_info_prefix(zf, wheel_path, members=listed)
        sboms_prefix = f"{dist_info}sboms/"
        members = dict(listed)
        if sbom_filename is not None:
            arcname = f"{sboms_prefix}{sbom_filename}"
            if arcname not in members:
                return None
            return EmbeddedSbomLocation(
                arcname=arcname, data=read_wheel_sbom(zf, members[arcname])
            )

        candidates = [
            name
            for name in members
            if name.startswith(sboms_prefix)
            and name != sboms_prefix
            # Direct children of sboms/ only -- a nested entry like
            # sboms/extra/notes.txt isn't itself an embedded SBOM and
            # shouldn't trigger a false "multiple SBOMs" ambiguity.
            and "/" not in name[len(sboms_prefix) :]
        ]
        if not candidates:
            return None
        if len(candidates) > 1:
            # As sbom_filename takes them: without the directory.
            names = sorted(name.removeprefix(sboms_prefix) for name in candidates)
            raise wheel_sbom_ambiguous(wheel_path.name, names)
        arcname = candidates[0]
        return EmbeddedSbomLocation(
            arcname=arcname, data=read_wheel_sbom(zf, members[arcname])
        )
