# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The SPDX 3 compact type name of a binding object, the one lookup every
reader of an element's type shares.

See also: :mod:`pitloom.id_registry._ambiguous` (``compact_type_of``, with
the class name as fallback), :mod:`pitloom.core.model_stub`.
"""

from __future__ import annotations

from typing import Any


def compact_type(obj: Any) -> str | None:
    """*obj*'s SPDX 3 compact type name (``software_Package``), or ``None``
    when it is no binding object or states none."""
    get_compact_type = getattr(obj, "get_compact_type", None)
    found = get_compact_type() if get_compact_type is not None else None
    return found if isinstance(found, str) else None
