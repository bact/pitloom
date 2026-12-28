# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The JSON of a project's ``codemeta.json``, a licence source.

See also: :mod:`pitloom.extract._license_detect`, which reads its licence.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from pitloom.core.internal_error import reraise_internal
from pitloom.core.json_encoding import failed_as_utf8
from pitloom.messages import emit
from pitloom.messages.files import LICENSE_USE, warn_file_unreadable
from pitloom.messages.text import JSON_MALFORMED, json_failure

__all__ = ["codemeta_object"]

log = logging.getLogger(__name__)


def codemeta_object(raw: bytes, shown: str, place: str | None) -> dict[str, Any] | None:
    """The JSON object *raw*, a ``codemeta.json`` named *shown*; ``None``
    with one ``WARNING:`` a process for *place*, its absolute path (``None``:
    each time), when the parser cannot read it (``json-malformed``: a syntax
    error or a limit of it; ``file-unreadable/not-utf8``) or it holds no
    object."""
    once = None if place is None else f"codemeta:{place}"
    try:
        # json.loads(bytes) strips a leading UTF-8 BOM; a decoded str would not.
        data = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        if failed_as_utf8(exc):
            warn_file_unreadable(log, exc, file=shown, use=LICENSE_USE, once=once)
            return None
        emit(
            log,
            JSON_MALFORMED,
            logging.WARNING,
            once=once,
            file=shown,
            use=LICENSE_USE,
            **json_failure(exc, "WARNING"),
        )
        return None
    if not isinstance(data, dict):
        emit(
            log,
            JSON_MALFORMED,
            logging.WARNING,
            once=once,
            file=shown,
            use=LICENSE_USE,
        )
        return None
    return data
