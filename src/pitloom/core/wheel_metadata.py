# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The headers of a wheel's own ``METADATA``.

See also: :mod:`pitloom.core.wheel_dist_info` (which ``.dist-info`` is the
wheel's own, and the caps) and :mod:`pitloom.core.core_metadata_text` (the
decoding).
"""

from __future__ import annotations

import email.message
import email.parser
import logging
import zipfile
from collections.abc import Iterable

from pitloom.core.core_metadata_text import decode_core_metadata
from pitloom.core.wheel_dist_info import (
    HeaderBlockOverCap,
    read_header_block,
    refuse_unreadable,
)
from pitloom.messages.files import warn_over_cap
from pitloom.messages.text import warn_metadata_not_utf8
from pitloom.messages.wheels import warn_metadata_missing

__all__ = ["read_metadata_headers"]

log = logging.getLogger(__name__)


def read_metadata_headers(
    zf: zipfile.ZipFile,
    members: Iterable[tuple[str, zipfile.ZipInfo]],
    prefix: str,
    archive: str,
    *,
    report: bool = True,
    say_replaced: bool = False,
) -> email.message.Message | None:
    """The headers of the ``METADATA`` in the ``.dist-info`` *prefix*
    (``"<dir>/"``), parsed, or ``None``: the wheel's identity is unknown.

    The one place every reader of a wheel's ``METADATA`` goes through, so
    that none can parse more than the headers or read more than the caps
    allow, and each says why it found nothing in the same words. One
    ``WARNING:`` where the member is absent, or its header block is over
    :data:`~pitloom.core.wheel_dist_info.MAX_METADATA_BYTES` or
    :data:`~pitloom.core.wheel_dist_info.MAX_METADATA_HEADERS`; none with
    *report* false, for a caller whose own message says so. A byte that is
    not UTF-8 is read as U+FFFD, with a ``WARNING:`` when *say_replaced*
    (the one reader that writes the values into an SBOM).

    Raises:
        WheelRefused: The member cannot be read.
    """
    target = f"{prefix}METADATA"
    info = next((i for name, i in members if name == target), None)
    if info is None:
        if report:
            warn_metadata_missing(log, archive, target)
        return None
    try:
        with refuse_unreadable(archive, info.orig_filename), zf.open(info) as member:
            block = read_header_block(member)
    except HeaderBlockOverCap as over:
        if report:
            where = f"{archive}:{info.orig_filename}"
            warn_over_cap(log, over.cap, where, "identity unknown")
        return None
    text, replaced = decode_core_metadata(block)
    if replaced and say_replaced:
        warn_metadata_not_utf8(log, file=f"{archive}:{info.orig_filename}")
    return email.parser.HeaderParser().parsestr(text)
