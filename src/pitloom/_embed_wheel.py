# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""ZIP archive manipulation and PEP 770 embedding for wheel files.

See also:
- :mod:`pitloom.embed` for full SBOM generation and embed coordination.
- :mod:`pitloom._wheel_sbom_location` for locating an *already*-embedded
  SBOM (read-only, shared with `verify-wheel`/`validate-wheel`) -- this
  module is about *writing* a new one.
- :mod:`pitloom._embed_wheel_checks` for the refusals run before the embed.
- :mod:`pitloom._embed_wheel_record` for the ``RECORD`` and entry timestamp.
"""

from __future__ import annotations

import contextlib
import copy
import dataclasses
import logging
import os
import shutil
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from pitloom._embed_stale import replaces_foreign_sbom, stale_sboms
from pitloom._embed_wheel_checks import (
    RECORD_SIGNATURES,
    refuse_unembeddable,
    validate_sbom_filename,
)
from pitloom._embed_wheel_record import (
    calculate_record_hash,
    check_record_size,
    checked_creation_datetime,
    read_record,
    resolve_zip_timestamp,
    update_record_lines,
)
from pitloom._sbom_document import embedded_extension, one_sbom_check
from pitloom._sbom_file_hashes import wheel_hash_before_embed
from pitloom._sbom_io import coded_write
from pitloom._wheel_sbom_location import (
    check_embedded_sbom,
    find_dist_info_prefix,
    read_wheel_name_version,
)
from pitloom.core.archive_member_names import (
    check_size,
    checked_directories,
    checked_name,
)
from pitloom.core.bool_arguments import checked_bools
from pitloom.core.document import stated_name
from pitloom.core.file_hash import sha256_digest
from pitloom.core.file_names import (
    default_sbom_basename,
    escape_file_name_part,
    holds_no_credential,
)
from pitloom.core.invocation import run_within
from pitloom.core.sbom_extension import SPDX3_JSONLD_EXTENSION
from pitloom.core.wheel_dist_info import (
    MAX_NAME_CHARS,
    RefusingReader,
    open_wheel_zip,
    refuse_unreadable,
    require_wheel_file,
    wheel_members,
)
from pitloom.logging_config import configure_logging
from pitloom.messages import emit
from pitloom.messages.build import FILE_UNWRITABLE_MODE
from pitloom.messages.config import (
    Parameter,
    invalid_type,
    invalid_value,
    require_path_argument,
)
from pitloom.messages.wheel_sboms import (
    REPLACED_LINE,
    say_entry_date_ceiled,
    say_held_sbom,
    warn_wheel_hash,
)

log = logging.getLogger(__name__)

_DEFAULT_FILE_ATTR = 0o644 << 16


@dataclasses.dataclass(frozen=True)
class _EmbedPlan:
    """Everything :func:`embed_sbom_in_wheel` needs to rewrite the archive."""

    sbom_arcname: str
    record_arcname: str
    new_record_bytes: bytes
    stale_arcnames: frozenset[str]
    replaces_foreign: bool
    timestamp: tuple[int, int, int, int, int, int]
    timestamp_floored: bool


def _derive_wheel_sbom_filename(
    zf: zipfile.ZipFile,
    dist_info: str,
    identity: tuple[str | None, str | None] | None = None,
    members: list[tuple[str, zipfile.ZipInfo]] | None = None,
) -> str:
    """Derive default SBOM filename from wheel METADATA, or from *identity*,
    the name and version a caller already read from it (no second read, so
    no second warning). Control characters, whitespace, ``/``, ``\\`` and
    ``:`` are replaced in name and version
    (:func:`pitloom.core.file_names.escape_file_name_part`). Where the name
    would exceed ``MAX_NAME_CHARS`` characters (no file system installs
    it), the ``.dist-info`` directory's name is used, as with no name/version
    (a blank name or the legacy ``UNKNOWN`` is none:
    :func:`~pitloom.core.document.stated_name`), or with one that holds a
    credential (:func:`~pitloom.core.file_names.holds_no_credential`);
    ``sbom`` where that name holds one too."""
    if identity is None:
        identity = read_wheel_name_version(zf, dist_info, members=members)
    meta_name, meta_version = identity or (None, None)
    usable = holds_no_credential(meta_name) and holds_no_credential(meta_version)
    if meta_name and meta_version and stated_name(meta_name) and usable:
        derived = (
            f"{default_sbom_basename(meta_name, meta_version)}{SPDX3_JSONLD_EXTENSION}"
        )
        if len(derived) <= MAX_NAME_CHARS:
            return derived
    folder = dist_info.rstrip("/").removesuffix(".dist-info")
    prefix = escape_file_name_part(folder) if holds_no_credential(folder) else ""
    return (
        f"{prefix}{SPDX3_JSONLD_EXTENSION}"
        if prefix
        else f"sbom{SPDX3_JSONLD_EXTENSION}"
    )


def _check_new_size(
    zf: zipfile.ZipFile, replaced: set[str], added: tuple[bytes, ...], archive: str
) -> None:
    """Refuse a wheel that would be over a cap
    (:func:`~pitloom.core.archive_member_names.check_size`): *zf* without the
    members *replaced*, with those of the contents *added*."""
    kept = [info for info in zf.infolist() if info.orig_filename not in replaced]
    size = sum(info.file_size for info in kept) + sum(map(len, added))
    check_size(len(kept) + len(added), size, archive)


# One keyword more than the ratchet: the name a message gives the wheel.
# pylint: disable-next=too-many-arguments
def _plan_embed(
    original_zf: zipfile.ZipFile,
    dist_info: str,
    members: list[tuple[str, zipfile.ZipInfo]],
    sbom_filename: str | None,
    sbom_bytes: bytes,
    identity: tuple[str | None, str | None] | None = None,
    *,
    archive: str,
    created: datetime | None = None,
) -> _EmbedPlan:
    """Resolve target arcname, updated RECORD, and timestamp for an embed.

    *members* are the wheel's
    :func:`~pitloom.core.wheel_dist_info.wheel_members`. The caller has run
    :func:`~pitloom._embed_wheel_checks.refuse_unembeddable`: there is a
    ``RECORD``, and the rewrite matches raw names, so a non-conforming
    ``.dist-info`` name would leave the old ``RECORD`` or SBOM beside its
    replacement. *archive* is the wheel's file name as the caller was given
    it, which a message names it by; *created* the creation date the run pins.

    Raises:
        ValueError: ``RECORD`` is not UTF-8 or not CSV, or the SBOM, its
            name or its row puts the wheel over a cap (``over-cap``).
    """
    members_by_name = dict(members)
    target_name = (
        sbom_filename
        if sbom_filename is not None
        else _derive_wheel_sbom_filename(
            original_zf, dist_info, identity, members
        ).removesuffix(SPDX3_JSONLD_EXTENSION)
        + embedded_extension(sbom_bytes)
    )
    validate_sbom_filename(target_name)
    sbom_arcname = f"{dist_info}sboms/{target_name}"
    # The wheel to write is one Pitloom reads again.
    checked_name(sbom_arcname, archive)
    checked_directories((*members_by_name, sbom_arcname), archive)
    check_embedded_sbom(sbom_bytes, archive, sbom_arcname)
    record_arcname = f"{dist_info}RECORD"
    stale_arcnames = stale_sboms(
        original_zf, members_by_name, dist_info, sbom_arcname, identity, archive=archive
    ) | {
        f"{dist_info}{signature}"
        for signature in RECORD_SIGNATURES
        if f"{dist_info}{signature}" in members_by_name
    }
    record_info = members_by_name[record_arcname]
    new_record = update_record_lines(
        read_record(original_zf, record_info, archive),
        sbom_arcname,
        calculate_record_hash(sbom_bytes),
        len(sbom_bytes),
        dist_info,
        stale_arcnames,
    ).encode("utf-8")
    check_record_size(len(new_record), archive)
    _check_new_size(
        original_zf,
        {*stale_arcnames, record_arcname, sbom_arcname},
        (new_record, sbom_bytes),
        archive,
    )
    timestamp, timestamp_floored = resolve_zip_timestamp(record_info.date_time, created)
    if timestamp_floored and timestamp[0] > 2000:
        # Clamped to the ZIP ceiling, not raised to the 1980 floor.
        say_entry_date_ceiled(log, archive)
        timestamp_floored = False
    return _EmbedPlan(
        sbom_arcname=sbom_arcname,
        record_arcname=record_arcname,
        new_record_bytes=new_record,
        stale_arcnames=stale_arcnames,
        replaces_foreign=replaces_foreign_sbom(
            original_zf, members_by_name.get(sbom_arcname), sbom_bytes
        ),
        timestamp=timestamp,
        timestamp_floored=timestamp_floored,
    )


def _copy_member(
    original_zf: zipfile.ZipFile,
    new_zf: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    name: str,
) -> None:
    """Copy the member *info* of *original_zf*, the wheel *name*, to *new_zf*."""
    with refuse_unreadable(name, info.orig_filename):
        source = original_zf.open(info, "r")
    # A copy: opening a member to write resets the sizes and the CRC of its
    # entry, which the reader of *source* checks.
    entry = copy.copy(info)
    with source, new_zf.open(entry, "w") as dst:
        shutil.copyfileobj(RefusingReader(source, name, info.orig_filename), dst)


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _rewrite_wheel_archive(
    wheel_path: Path,
    original_zf: zipfile.ZipFile,
    sbom_arcname: str,
    sbom_bytes: bytes,
    record_arcname: str,
    record_bytes: bytes,
    timestamp: tuple[int, int, int, int, int, int],
    stale_arcnames: frozenset[str] = frozenset(),
    *,
    name: str | None = None,
) -> Path:
    """Write updated entries to a temporary file next to *wheel_path*.

    *name* is the wheel's file name as the caller gave it, where *wheel_path*
    is the resolved file: what the refusals and the temporary file name use.
    """
    name = wheel_path.name if name is None else name
    with tempfile.NamedTemporaryFile(
        dir=wheel_path.parent,
        delete=False,
        prefix=f"{Path(name).stem}.",
        suffix=".tmp",
    ) as temp_file:
        temp_path = Path(temp_file.name)

    try:
        with zipfile.ZipFile(
            temp_path, "w", compression=zipfile.ZIP_DEFLATED
        ) as new_zf:
            for info in original_zf.infolist():
                if info.filename in (record_arcname, sbom_arcname):
                    continue
                if info.filename in stale_arcnames:
                    continue
                _copy_member(original_zf, new_zf, info, name)

            sbom_info = zipfile.ZipInfo(sbom_arcname, date_time=timestamp)
            sbom_info.compress_type = zipfile.ZIP_DEFLATED
            sbom_info.external_attr = _DEFAULT_FILE_ATTR
            new_zf.writestr(sbom_info, sbom_bytes)

            rec_info = zipfile.ZipInfo(record_arcname, date_time=timestamp)
            rec_info.compress_type = zipfile.ZIP_DEFLATED
            rec_info.external_attr = _DEFAULT_FILE_ATTR
            new_zf.writestr(rec_info, record_bytes)

        return temp_path
    except BaseException:
        with contextlib.suppress(OSError):
            temp_path.unlink(missing_ok=True)
        raise


def _restore_mode(wheel_path: Path, mode: int, name: str) -> None:
    """Give the rewritten *wheel_path* the *mode* it had; one that cannot be
    set is a ``WARNING:`` naming the wheel *name*."""
    try:
        os.chmod(wheel_path, mode)
    except OSError as exc:
        emit(log, FILE_UNWRITABLE_MODE, logging.WARNING, file=name, failure=exc)


@checked_bools
@run_within(one_sbom_check)
def embed_sbom_in_wheel(
    wheel_path: Path | str,
    sbom_content: str | bytes,
    *,
    sbom_filename: str | None = None,
    identity: tuple[str | None, str | None] | None = None,
    allow_signed_wheel: bool = False,
    creation_datetime: str | None = None,
) -> tuple[Path, str, tuple[str, ...], bool]:
    """Embed an SPDX 3 SBOM into a built wheel archive (PEP 770).

    A wheel carrying ``RECORD.jws``/``RECORD.p7s`` is refused unless
    *allow_signed_wheel*: the embed rewrites ``RECORD``, so the signature
    would no longer verify, and it is removed (the removed names are in the
    result, as for a stale SBOM).

    *identity* is the wheel's declared (name, version), where the caller has
    already read them from its ``METADATA``: the default file name is made
    from it, and ``METADATA`` is not read, or warned about, again.

    *creation_datetime* (ISO 8601) is the pinned creation date of the SBOM,
    where there is one: the date of the ZIP entries written, before
    ``SOURCE_DATE_EPOCH``. With neither, they keep the date of the wheel's
    ``RECORD``. The SBOM's own ``created`` is never read or changed.

    An SBOM that states the SHA-256 of the wheel file, as one made with
    :func:`~pitloom.assemble.generate_wheel_sbom` does, is embedded with a
    ``WARNING:`` (``wheel-sbom-conflict``): the embed changes the file.
    :func:`~pitloom.embed.embed_wheel_sbom` makes one without it.

    A file already under the new SBOM's name is replaced, with a ``WARNING:``
    (``wheel-sbom-conflict/held``) when it does not say Pitloom made it.

    Returns:
        ``(wheel path, SBOM arcname in the wheel, arcnames removed, floored)``:
        the removed names are stale SBOMs and signature files; *floored* is
        true when the ZIP entry timestamp was raised to 1980-01-01, the
        earliest a ZIP can hold.

    Raises:
        pitloom.messages.CodedTypeError: An argument is of the wrong type
            (a path that is no ``str`` or ``os.PathLike``, a ``bool``
            that is not one): ``option-invalid``, before anything is read.
        FileNotFoundError: Nothing is at *wheel_path*, or not a regular
            file (``input-not-found``, carrying the code).
        ValueError: *sbom_content* is empty or white space only, or
            *creation_datetime* no ISO 8601 datetime (``option-invalid``), or
            the wheel's content is bad (missing/ambiguous ``.dist-info``), or
            the wheel is refused
            (:class:`~pitloom.core.wheel_dist_info.WheelRefused`): not a ZIP
            archive, a member cannot be read (damaged, encrypted,
            unsupported, badly named), two members have one name or one
            holds a NUL, or a member of its own ``.dist-info`` has a
            non-conforming name, or it has no ``RECORD`` or one over its
            cap or not CSV, or it is signed and not *allow_signed_wheel*.
            The wheel is left as it was.
        pitloom.messages.CodedValueError: *wheel_path* cannot be looked at
            (``file-unreadable``: a directory on its way refuses search).
        pitloom.messages.CodedOSError: The system refused the write of the
            new wheel (no write permission on its directory, a full disk):
            ``file-unwritable``, the wheel named by its file name; or a read
            of a member (an I/O error): ``file-unreadable``. The wheel is
            left as it was.
        OSError: An environment problem opening the file itself (its own
            permissions, a transient I/O error) -- kept as its own
            exception type, not folded into ``ValueError``.
    """
    configure_logging()
    require_path_argument(wheel_path, "wheel_path")
    if sbom_filename is not None:
        validate_sbom_filename(sbom_filename)
    created = checked_creation_datetime(creation_datetime)
    require_wheel_file(wheel_path)
    wheel_obj = Path(wheel_path).resolve()

    if not isinstance(sbom_content, (str, bytes)):
        raise invalid_type(Parameter("sbom_content"), "sbom-content", sbom_content)
    sbom_bytes = (
        sbom_content.encode("utf-8") if isinstance(sbom_content, str) else sbom_content
    )
    if not sbom_bytes.strip():
        raise invalid_value(Parameter("sbom_content"), "sbom-content", got=sbom_content)

    orig_mode = wheel_obj.stat().st_mode if wheel_obj.exists() else None

    # Every use of the file name (which ``.dist-info`` is the wheel's own, what
    # a refusal names) is of the name as given; the resolved path, which a
    # symlink points elsewhere, is for the directory and the write only.
    named = Path(wheel_path).absolute()
    with open_wheel_zip(wheel_obj, name=named) as original_zf:
        members = wheel_members(original_zf, named.name)
        dist_info = find_dist_info_prefix(original_zf, named, members=members)
        refuse_unembeddable(named.name, dist_info, members, allow_signed_wheel)
        plan = _plan_embed(
            original_zf,
            dist_info,
            members,
            sbom_filename,
            sbom_bytes,
            identity,
            archive=named.name,
            created=created,
        )
        # Asked before the embed changes the file; said once that has succeeded.
        wheel_hash = wheel_hash_before_embed(sbom_bytes, sha256_digest(wheel_obj).hex())
        with coded_write(named.name):
            temp_path = _rewrite_wheel_archive(
                wheel_obj,
                original_zf,
                plan.sbom_arcname,
                sbom_bytes,
                plan.record_arcname,
                plan.new_record_bytes,
                plan.timestamp,
                plan.stale_arcnames,
                name=named.name,
            )

    try:
        with coded_write(named.name):
            os.replace(temp_path, wheel_obj)
        if orig_mode is not None:
            _restore_mode(wheel_obj, orig_mode, named.name)
    finally:
        if temp_path.exists():
            temp_path.unlink()

    if plan.replaces_foreign:
        say_held_sbom(log, named.name, plan.sbom_arcname, REPLACED_LINE)
    if wheel_hash is not None:
        warn_wheel_hash(log, named.name, wheel_hash)

    return (
        named,  # as given: later steps judge its name
        plan.sbom_arcname,
        tuple(sorted(plan.stale_arcnames)),
        plan.timestamp_floored,
    )
