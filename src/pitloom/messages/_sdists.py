# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An sdist Pitloom cannot read, refused as a whole (``sdist-unreadable``), or
read up to where its list breaks off (``sdist-unreadable/no-end``).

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

SDIST_NO_END_LINE: Final = Line(
    level="WARNING",
    template="ARCHIVE=%(archive)s: no end-of-archive mark after the last "
    "member read; members after it, if any, not listed",
)

SDIST_NO_END: Final = Message(
    code="sdist-unreadable/no-end",
    condition="unreadable",
    lines=(SDIST_NO_END_LINE,),
    summary="What follows the last member that could be read in a tar sdist is "
    "not the block of zeros a tar ends with: the file is cut short, or the next "
    "member's header is damaged. A few tools write a complete tar with no such "
    "block, so it is not refused.",
    did="Read the members before that place, and none after it: the SBOM is "
    "written, the command exits 0.",
    effect="thinner",
    actor="user",
    advice="Tell the user the SBOM may lack files of the sdist. They build or "
    "download the sdist again, or compare it with the digest its publisher "
    f"states, and run again. Do not repair the archive for them; {ASK_FIRST}",
    subject_key="ARCHIVE",
    since="0.26.1",
)

ENTRIES: Final[tuple[Message, ...]] = (SDIST_UNREADABLE, SDIST_NO_END)
