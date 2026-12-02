# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a value was stated -- a file and a field of it -- as typed facts,
and the provenance string made from them.

A reader that needs the file or the field again reads them here, never
back out of the string.

See also: :mod:`pitloom.core.lock_origin` (the same for a lock source).
"""

from __future__ import annotations

from typing import NamedTuple

from pitloom.core.provenance import provenance_segment, provenance_source

__all__ = ["FieldOrigin", "field_provenance"]


class FieldOrigin(NamedTuple):
    """The file and the field of it that state a value.

    Attributes:
        file: The file's name as provenance shows it (``"setup.cfg"``).
        field: The field's label (``"options.install_requires"``,
            ``"setup(install_requires=...)"``).
    """

    file: str
    field: str


def field_provenance(origin: FieldOrigin) -> str:
    """The provenance string of *origin*: ``Source: <file> | Field:
    <field>``."""
    return provenance_segment(provenance_source(origin.file), "Field", origin.field)
