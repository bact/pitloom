# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the tests of a licence file that is a link to nothing share: its
``file-unreadable`` line and the reasons.

See also: tests/extract/test_license_link.py and
tests/extract/test_license_link_archive.py.
"""

from __future__ import annotations

import pytest

from pitloom.core import claim as cm
from pitloom.extract._license_file_name import holds_the_licence
from pitloom.extract._license_outcomes import Unread
from tests._code_records import coded

#: The most licence files of a package that are read.
CAP = 32
GONE, LOOP = "dangling link", "loop of links"
LONG, OUT = "link target too long", "outside the project directory"

#: What the reader of a link to nothing tells its caller.
UNREADABLE = Unread(cm.OUTCOME_FAILED, cm.REASON_FILE_UNREADABLE)


def line(file: str, why: str = GONE) -> str:
    return f"FILE={file}: could not read for license files; {why}"


def open_line(file: str, why: str = GONE) -> str:
    """The same of a source of the main package: one that is a licence file, and not
    outside, leaves its licence open."""
    if why == OUT or not holds_the_licence(file.rpartition(":")[2]):
        return line(file, why)
    return (
        f"FILE={file}: could not read the licence file; {why}; "
        "so Pitloom concludes no licence"
    )


def said(caplog: pytest.LogCaptureFixture) -> list[str]:
    found = coded(caplog)
    return [text for code, text in found if (code or "").startswith("file-unreadable")]


def over_cap(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [text for code, text in coded(caplog) if code == "over-cap"]
