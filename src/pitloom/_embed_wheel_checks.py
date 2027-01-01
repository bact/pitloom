# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The refusals of a wheel embed (PEP 770): the SBOM file name, a
non-conforming ``.dist-info`` name, no ``RECORD`` or one over its cap, a
signed one.

See also: :mod:`pitloom._embed_wheel` (the embed, which runs these);
:mod:`pitloom._embed_wheel_record` for the ``RECORD`` it rewrites.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

from pitloom._embed_wheel_record import check_record_size
from pitloom._wheel_sbom_location import find_dist_info_prefix
from pitloom.core.file_names import is_plain_file_name
from pitloom.core.wheel_dist_info import open_wheel_zip, wheel_members
from pitloom.messages.config import Parameter, invalid_type, invalid_value
from pitloom.messages.wheels import (
    refuse_no_record,
    refuse_non_conforming,
    refuse_signed,
)

#: Files that sign the ``RECORD`` an embed rewrites: left in, they would sign
#: bytes that no longer exist. Removed, and reported (see
#: :func:`pitloom.cli.commands._embed_wheel_batch.report_embed_result`).
RECORD_SIGNATURES: tuple[str, ...] = ("RECORD.jws", "RECORD.p7s")


def validate_sbom_filename(sbom_file_name: str) -> None:
    """Guard against path traversal in an embedded SBOM file name (CWE-22).

    Raises:
        pitloom.messages.CodedTypeError: *sbom_file_name* is not a string
            (``option-invalid``).
        pitloom.messages.CodedValueError: (a ``ValueError``) *sbom_file_name*
            is not a plain file name (``option-invalid``).
    """
    if not isinstance(sbom_file_name, str):
        raise invalid_type(Parameter("sbom_filename"), "file-name", sbom_file_name)
    if not is_plain_file_name(sbom_file_name):
        raise invalid_value(Parameter("sbom_filename"), "file-name", got=sbom_file_name)


def _refuse_non_conforming_names(
    archive: str, dist_info: str, members: list[tuple[str, zipfile.ZipInfo]]
) -> None:
    """Refuse a wheel one of whose own ``.dist-info`` members is stored under
    a name that is not its install-location name."""
    for name, info in members:
        if name.startswith(dist_info) and info.orig_filename != name:
            raise refuse_non_conforming(archive, info.orig_filename)


def _check_record(
    archive: str, dist_info: str, members: list[tuple[str, zipfile.ZipInfo]]
) -> None:
    """Refuse a wheel without a ``RECORD``: one written with the SBOM's row
    alone would say that the wheel holds no other file. One whose ``RECORD`` the
    index states to be over its cap is refused before a byte of it is read."""
    record = f"{dist_info}RECORD"
    info = dict(members).get(record)
    if info is None:
        raise refuse_no_record(archive, record)
    check_record_size(info.file_size, archive)


def _refuse_signed_wheel(
    archive: str, dist_info: str, members: list[tuple[str, zipfile.ZipInfo]]
) -> None:
    """Refuse a wheel that carries a ``RECORD`` signature: the embed rewrites
    ``RECORD``, so the signature would stop verifying."""
    names = {name for name, _ in members}
    for signature in RECORD_SIGNATURES:
        if f"{dist_info}{signature}" in names:
            raise refuse_signed(archive, f"{dist_info}{signature}")


def refuse_unembeddable(
    archive: str,
    dist_info: str,
    members: list[tuple[str, zipfile.ZipInfo]],
    allow_signed_wheel: bool,
) -> None:
    """The refusals of an embed that need only the wheel's index, in order."""
    _refuse_non_conforming_names(archive, dist_info, members)
    _check_record(archive, dist_info, members)
    if not allow_signed_wheel:
        _refuse_signed_wheel(archive, dist_info, members)


def refuse_unembeddable_wheel(wheel_path: Path, allow_signed_wheel: bool) -> None:
    """Raise what :func:`pitloom._embed_wheel.embed_sbom_in_wheel` would, for
    a signed wheel, one without a ``RECORD`` or with one over its cap, or a
    non-conforming ``.dist-info`` name, from the wheel's index alone.

    For a caller that generates the SBOM first: a refusal found afterwards
    would have cost that work (a PEP 517 build, with ``--allow-build``). The
    same checks, in the same order, as
    :func:`pitloom._embed_wheel.embed_sbom_in_wheel`.

    Raises:
        ValueError: As :func:`pitloom._embed_wheel.embed_sbom_in_wheel`, for
            those checks, or a wheel it refuses as a whole.
        OSError: *wheel_path* cannot be opened.
    """
    with open_wheel_zip(wheel_path) as zf:
        members = wheel_members(zf, wheel_path.name)
        dist_info = find_dist_info_prefix(zf, wheel_path, members=members)
    refuse_unembeddable(wheel_path.name, dist_info, members, allow_signed_wheel)
