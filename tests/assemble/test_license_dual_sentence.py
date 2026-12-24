# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A plain sentence that offers two licences: as the whole of a project's
``LICENSE`` it is the package's licence; in a README or in the header of a
source file it is not.

See also: tests/assemble/test_root_licences.py (the other licence files).
"""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path

import pytest
from packaging.version import Version

from tests._root_licence import ROUTES, Sources, said

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

#: LicenseID reads the sentence from this version on.
_READ = Version(version("licenseid")) >= Version("0.10.6")
_SENTENCE = (
    "This program is dual-licensed under the Apache License, Version 2.0 and the\n"
    "GNU General Public License as published by the Free Software Foundation;\n"
    "version 2.0 or (at your option) any later version. You can redistribute it\n"
    "and/or modify it under the terms of either of these two licenses.\n"
)
_HEADER = "".join(f"# {line}\n" for line in _SENTENCE.splitlines())


@pytest.mark.skipif(not _READ, reason="LicenseID reads no licence in the sentence")
@pytest.mark.parametrize("route", ROUTES)
def test_the_whole_of_a_licence_file(tmp_path: Path, route: str) -> None:
    sources = Sources(files={"LICENSE": _SENTENCE.encode()})
    found = said(ROUTES[route](tmp_path, sources))
    licence = ["Apache-2.0 OR GPL-2.0-or-later"]
    assert (found.declared, found.concluded) == (licence, licence)


@pytest.mark.parametrize("route", ROUTES)
def test_in_another_file(tmp_path: Path, route: str) -> None:
    sources = Sources(
        files={
            "README.md": f"# demo\n\n{_SENTENCE}".encode(),
            "setup_helper.py": _HEADER.encode(),
        }
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert (found.declared, found.concluded) == ([], [])
