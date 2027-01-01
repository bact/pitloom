# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``RECORD`` and ZIP entry timestamp of a wheel embed (PEP 376/770).

See also: :mod:`pitloom._embed_wheel` (the embed, which calls these);
:mod:`pitloom._embed_wheel_checks` for the refusals run before it.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import zipfile
from datetime import datetime, timezone
from typing import Final

from pitloom._wheel_sbom_location import read_wheel_member
from pitloom.core.creation import iso_datetime_or_none, resolve_source_date_epoch
from pitloom.messages.config import Parameter, invalid_type, invalid_value
from pitloom.messages.files import Cap
from pitloom.messages.wheels import refuse_archive_over_cap, refuse_unreadable_member

#: Upper bound on the bytes of a ``RECORD`` an embed reads or writes: five times
#: the largest one seen, and room for 167 bytes for each of the
#: :data:`~pitloom.core.archive_member_names.MAX_MEMBERS` members of a wheel.
MAX_RECORD_BYTES: Final = 32 * 1024 * 1024

_ZIP_EPOCH_FLOOR = datetime(1980, 1, 1, tzinfo=timezone.utc)
# The last whole two-second step of 2107, the latest a ZIP DOS date holds.
_ZIP_EPOCH_CEILING = datetime(2107, 12, 31, 23, 59, 58, tzinfo=timezone.utc)


def resolve_zip_timestamp(
    recorded: tuple[int, int, int, int, int, int], created: datetime | None = None
) -> tuple[tuple[int, int, int, int, int, int], bool]:
    """The date of the entries an embed writes: *created*, the creation date
    the run pins, else ``SOURCE_DATE_EPOCH``, as for the SBOM's own
    ``created``; with neither, *recorded*, the date of the wheel's ``RECORD``
    and not the clock, so that the date does not change from run to run.

    The second item is true when the time was moved into the range a ZIP
    entry can record (1980-01-01 to 2107-12-31 23:59:58).

    Raises:
        ValueError: ``SOURCE_DATE_EPOCH`` is set and no date, whether or not
            *created* is given.
    """
    epoch_dt = resolve_source_date_epoch()
    pinned = epoch_dt if created is None else created
    if pinned is None:
        return recorded, False
    clamped = min(max(pinned, _ZIP_EPOCH_FLOOR), _ZIP_EPOCH_CEILING)
    when = clamped.astimezone(timezone.utc)
    return (
        (when.year, when.month, when.day, when.hour, when.minute, when.second),
        clamped != pinned,
    )


def checked_creation_datetime(value: str | None) -> datetime | None:
    """*value*, the ``creation_datetime`` of an embed, as a datetime; ``None``
    for none.

    Raises:
        pitloom.messages.CodedTypeError: *value* is not a string
            (``option-invalid``).
        pitloom.messages.CodedValueError: *value* is no ISO 8601 datetime
            (``option-invalid``).
    """
    if value is None:
        return None
    where = Parameter("creation_datetime")
    if not isinstance(value, str):
        raise invalid_type(where, "datetime", value)
    parsed = iso_datetime_or_none(value)
    if parsed is None:
        raise invalid_value(where, "datetime", got=value)
    return parsed


def calculate_record_hash(content: bytes) -> str:
    """Compute base64url SHA-256 digest without trailing padding (PEP 376)."""
    digest = hashlib.sha256(content).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def update_record_lines(
    record_rows: list[list[str]],
    sbom_arcname: str,
    sbom_hash: str,
    sbom_size: int,
    dist_info_prefix: str,
    stale_arcnames: frozenset[str] = frozenset(),
) -> str:
    """The text of a RECORD of *record_rows* (:func:`read_record`) with the SBOM
    entry updated or inserted, and RECORD,, intact."""
    rows: list[list[str]] = []
    found_sbom = False
    record_arcname = f"{dist_info_prefix}RECORD"

    for row in record_rows:
        if not row:
            continue
        if row[0] == sbom_arcname:
            rows.append([sbom_arcname, f"sha256={sbom_hash}", str(sbom_size)])
            found_sbom = True
        elif row[0] == record_arcname or row[0] in stale_arcnames:
            continue
        else:
            rows.append(row)

    if not found_sbom:
        rows.append([sbom_arcname, f"sha256={sbom_hash}", str(sbom_size)])

    rows.append([record_arcname, "", ""])

    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerows(rows)
    return out.getvalue()


def check_record_size(size: int, archive: str) -> None:
    """Refuse the wheel *archive* when its ``RECORD``, of *size* bytes, is over
    :data:`MAX_RECORD_BYTES`.

    Raises:
        pitloom.messages.wheels.WheelRefused: It is (``over-cap``).
    """
    if size > MAX_RECORD_BYTES:
        cap = Cap(MAX_RECORD_BYTES, "byte", "record-size")
        raise refuse_archive_over_cap(archive, cap)


def read_record(
    zf: zipfile.ZipFile, info: zipfile.ZipInfo, archive: str
) -> list[list[str]]:
    """The rows of ``RECORD``, without its blank lines.

    Raises:
        ValueError: ``RECORD`` cannot be read, or is not UTF-8 or not CSV
            :mod:`csv` reads.
    """
    try:
        text = read_wheel_member(zf, info).decode("utf-8")
        return [row for row in csv.reader(io.StringIO(text)) if row]
    except (UnicodeDecodeError, csv.Error) as exc:
        raise refuse_unreadable_member(archive, info.orig_filename, exc) from exc
