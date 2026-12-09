# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""LicenseID's installed version as a test wants it read: another
version, or one that cannot be read.

See also: ``tests/extract/test_licenseid_tool.py`` (the lookup) and
``tests/conftest.py`` (the version read is forgotten before each test).
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from importlib.metadata import PackageNotFoundError
from unittest import mock

from pitloom.extract import _licenseid_tool as tool_mod

#: What the lookup of a version can give when it cannot be read: each
#: error the reader names (``importlib.metadata.version`` raises the
#: first and the third today), and the ``None`` of metadata that is
#: missing or has no ``Version``.
UNREADABLE: dict[str, object] = {
    "not-installed": PackageNotFoundError("licenseid"),
    "no-version-key": KeyError("Version"),
    "not-text": UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"),
    "not-opened": PermissionError(13, "denied"),
    "none": None,
}


@contextlib.contextmanager
def licenseid_version_as(found: object) -> Iterator[mock.MagicMock]:
    """Make the lookup of LicenseID's version raise *found*, an exception,
    or return it; gives the lookup's mock. Nothing read before or inside
    is kept after."""
    tool_mod.clear_version_cache()
    try:
        with mock.patch.object(tool_mod, "version", autospec=True) as lookup:
            if isinstance(found, BaseException):
                lookup.side_effect = found
            else:
                lookup.return_value = found
            yield lookup
    finally:
        tool_mod.clear_version_cache()
