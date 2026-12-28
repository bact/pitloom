# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The values only the PyPI lines name: the project PyPI answered for, the
hosts a file may be on, and a release passed over.

See also: :mod:`pitloom.messages._fields` (every field, these included),
:mod:`pitloom.messages._pypi` and :mod:`pitloom.messages._pypi_info` (the
lines).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from pitloom.messages._field_type import Field
from pitloom.messages._field_writers import free_name_text, free_text

#: The PyPI lines' fields.
PYPI_FIELDS: Final[Mapping[str, Field]] = MappingProxyType(
    {
        "answered": Field(
            r".+",
            free_text,
            "<answered>",
            "the project name PyPI answered for, as its answer gives it; in quotes, "
            "escaped, when it holds a control character",
            free=True,
        ),
        "hosts": Field(
            r".+",
            free_text,
            "<hosts>",
            "the hosts Pitloom fetches PyPI files from, comma-separated "
            "(`files.pythonhosted.org`)",
            free=True,
        ),
        "skipped_version": Field(
            r".+",
            free_name_text,
            "<skipped-version>",
            "the release that would have been read had it a usable file, as PyPI "
            "lists it, cut when it is long; escaped when it holds a control "
            "character",
            free=True,
        ),
    }
)
