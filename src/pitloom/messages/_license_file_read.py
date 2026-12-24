# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a package's own licence file gave: one ``INFO:`` line for each file
read. The project's are said on every run, a dependency's with ``-v`` only.

See also: :mod:`pitloom.messages._license_expression` (a notice and several
texts, two of the outcomes), :mod:`pitloom.messages.licences` (the public
names) and :mod:`pitloom.extract._license_root_files` (what says them).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._summary import Summary
from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.26.0"
_TOPIC: Final = "licences"
_ONCE: Final = "Said once per file and text per process."
_STATE_IT: Final = (
    "the author states the licence in project.license as an SPDX license "
    "expression, and generates again"
)

LICENSE_FILE_READ: Final = Summary(
    template="FILE=%(file)s: licence file read as %(expression)s",
    meaning="The licence that a licence file states. A dependency's file has "
    "this line with -v only.",
    topic=_TOPIC,
)
LICENSE_FILE_AS_STATED: Final = Summary(
    template="FILE=%(file)s: licence file names %(expression)s, as stated",
    meaning="A licence file that does not settle its licence alone (a notice, "
    "a text that several licences share) agrees with the licence concluded.",
    topic=_TOPIC,
)
LICENSE_FILE_NO_LICENSE: Final = Summary(
    template="FILE=%(file)s: licence file names no licence; none read from it",
    meaning="A licence file whose text is no known licence's, is too short to "
    "be one, or holds copyright lines only, when nothing is declared from it.",
    topic=_TOPIC,
)
#: The lines with no code.
SUMMARIES: Final = (
    LICENSE_FILE_READ,
    LICENSE_FILE_AS_STATED,
    LICENSE_FILE_NO_LICENSE,
)

LICENSE_TIE: Final = Message(
    code="license-ambiguous/tie",
    condition="ambiguous",
    lines=(
        Line(
            level="INFO",
            template="FILE=%(file)s: matches several licences alike "
            "(%(licences)s); none read from it",
        ),
    ),
    summary="The text of a licence file matches several licences equally well, "
    "and no licence that the package states tells which.",
    did=f"Read no licence from the file. {_ONCE}",
    effect="none",
    actor="none",
    advice=f"Nothing to do. If the package is under one of them, {_STATE_IT}.",
    subject_key="FILE",
    since=_SINCE,
)

LICENSE_NEAR_MISS: Final = Message(
    code="license-ambiguous/near-miss",
    condition="ambiguous",
    lines=(
        Line(
            level="INFO",
            template="FILE=%(file)s: close to %(expression)s but not its text; "
            "no licence read from it",
        ),
    ),
    summary="The text of a licence file is close to a listed licence, but "
    "too much of it differs to be that licence: words changed, added or left "
    "out. The line names the closest one.",
    did=f"Read no licence from the file. {_ONCE}",
    effect="none",
    actor="none",
    advice="Nothing to do. If the change to the text is not meant, the author "
    f"restores the original; if the package is under that licence, {_STATE_IT}.",
    subject_key="FILE",
    since=_SINCE,
)

LICENSE_CUSTOM_TEXT: Final = Message(
    code="license-ambiguous/custom-text",
    condition="ambiguous",
    lines=(
        Line(
            level="INFO",
            template="FILE=%(file)s: no known licence's text; declared as "
            "%(expression)s, none concluded",
        ),
    ),
    summary="A licence file holds a text of its own, no licence LicenseID "
    "knows (a company's terms), and nothing else states a licence.",
    did="Declared the text as a custom licence, under a LicenseRef- made from "
    f"it, and concluded none. {_ONCE}",
    effect="none",
    actor="none",
    advice="Nothing to do when the text is the author's own. If it is a listed "
    f"licence in other words, {_STATE_IT}.",
    subject_key="FILE",
    since=_SINCE,
)

#: A licence file that is a pointer, in a checkout.
LICENSE_LFS_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: Git LFS pointer, not the licence text; no licence "
    "read from it; run 'git lfs pull' and generate again",
)
#: The same in a Git URL's temporary clone.
LICENSE_LFS_CLONE_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: Git LFS pointer, not the licence text; no licence "
    "read from it; clone with git lfs, then run on the directory",
)
LICENSE_LFS_POINTER: Final = Message(
    code="license-lfs-pointer",
    condition="lfs-pointer",
    lines=(LICENSE_LFS_LINE, LICENSE_LFS_CLONE_LINE),
    summary="A licence file at the root of the project (LICENSE, CITATION.cff) "
    "is a Git LFS pointer, so its text is not in the checkout.",
    did="Read no licence and no copyright notice from it; the other sources "
    "of the licence decide. Said once per file per process.",
    effect="weaker",
    actor="user",
    advice="Tell the user the SBOM's licence was made without that file. They "
    "run 'git lfs pull' in the checkout (for a Git URL: clone it with Git LFS "
    "and run Pitloom on that directory) and generate again. Do not pull or "
    f"clone for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

ENTRIES: Final = (
    LICENSE_TIE,
    LICENSE_NEAR_MISS,
    LICENSE_CUSTOM_TEXT,
    LICENSE_LFS_POINTER,
)
