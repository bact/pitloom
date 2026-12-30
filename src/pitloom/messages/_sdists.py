# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An sdist Pitloom cannot read, refused as a whole: ``sdist-unreadable``.

See also: :mod:`pitloom.messages._sdists_say` (what raises it),
:mod:`pitloom.messages._wheels` (the same for a wheel),
:mod:`pitloom.messages.wheels` (the page of both) and
:mod:`pitloom.extract.project._sdist_scan` (the reader).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

SDIST_UNOPENABLE_LINE: Final = Line(
    level="ERROR",
    template="ARCHIVE=%(archive)s: could not open as a ZIP or tar archive "
    "(%(exception_type)s); sdist refused",
)
SDIST_MEMBER_LINE: Final = Line(
    level="ERROR",
    template="ARCHIVE=%(archive)s ENTRY=%(member)s: could not read "
    "(%(exception_type)s); sdist refused",
)

SDIST_UNREADABLE: Final = Message(
    code="sdist-unreadable",
    condition="unreadable",
    lines=(SDIST_UNOPENABLE_LINE, SDIST_MEMBER_LINE),
    summary="An sdist given as a project could not be read: the file is not an "
    "archive of the kind its name says (.zip is a ZIP, any other a tar) that "
    "Python can open (damaged, cut short, another format), or one of its "
    "members could not be read (damaged, encrypted, a compression Python cannot "
    "read). The line names the exception's type only.",
    did="Refused the sdist as a whole: no SBOM is written, the command exits 1, "
    "and the library raises ValueError carrying the code.",
    effect="not-written",
    actor="user",
    advice="Tell the user Pitloom cannot read the sdist, as the line says: it is "
    "damaged, or (RuntimeError, NotImplementedError) it is encrypted or "
    "uses a compression this Python cannot read. They build or download the "
    f"sdist again, and run again. Do not repair the archive for them; {ASK_FIRST}",
    subject_key="ARCHIVE",
    since="0.26.1",
)

ENTRIES: Final[tuple[Message, ...]] = (SDIST_UNREADABLE,)
