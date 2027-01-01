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

from dataclasses import replace
from typing import Final

from pitloom.messages._field_tables import NO_LICENCE
from pitloom.messages._license_field_text import TIE_FIELD_LINES
from pitloom.messages._summary import Summary
from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.26.0"
_TOPIC: Final = "licences"
_ONCE: Final = "Said once per file, text and outcome per process."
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
    "a text that several licences share) agrees with the licence that the "
    "metadata states and the SBOM concludes.",
    topic=_TOPIC,
)
LICENSE_FILE_AS_ANOTHER: Final = Summary(
    template="FILE=%(file)s: licence file names %(expression)s, as another file does",
    meaning="The same, when the metadata states no such licence and another "
    "licence file is read as it.",
    topic=_TOPIC,
)
LICENSE_FILE_GPL_OF_LGPL: Final = Summary(
    template="FILE=%(file)s: licence file holds the GPL-3.0 text that the LGPL-3.0 "
    "text of %(other_path)s adds to; not declared",
    meaning="A package whose metadata states LGPL-3.0 ships both texts, as the "
    "LGPL 3.0 is an addition to the GPL 3.0: the second file is no other licence.",
    topic=_TOPIC,
)
LICENSE_FILE_VALUE: Final = Summary(
    template="FILE=%(file)s: licence file holds %(license)s, no SPDX licence; "
    "declared as written",
    meaning="A licence file of one line that is no SPDX licence (Dual, MIT OR "
    "Foo) is declared as a custom licence of these words.",
    topic=_TOPIC,
)
LICENSE_FILE_PLACEHOLDER: Final = Summary(
    template="FILE=%(file)s: licence file holds the placeholder %(license)s; "
    "NOASSERTION unless another source states a licence",
    meaning="A licence file that holds only UNKNOWN or NOASSERTION.",
    topic=_TOPIC,
)
LICENSE_FILE_NOT_TEXT: Final = Summary(
    template="FILE=%(file)s: licence file is not plain UTF-8 text; no licence "
    "read from it",
    meaning="A file named as a licence file that is a PDF, an RTF or another "
    "binary file, or text in another encoding (UTF-16): of a dependency, or where "
    "a library caller concludes a licence. Or a copyright notice in another "
    "encoding (Latin-1), which leaves the licence as it is.",
    topic=_TOPIC,
)
LICENSE_FILE_NO_LICENSE: Final = Summary(
    template="FILE=%(file)s: licence file names no licence; none read from it",
    meaning="A licence file whose text is no known licence's, is too short to "
    "be one, or holds copyright lines only, when nothing is declared from it.",
    topic=_TOPIC,
)
LICENSE_FILE_NAMES_LICENSES: Final = Summary(
    template="FILE=%(file)s: licence file names licences but holds the text of "
    "none; none read from it",
    meaning="A licence file that says in its own words which licences apply "
    "(Licensed under either of ...). The licence concluded, if any, is "
    "from another source; the line of a dependency does not say whether there is "
    "one.",
    topic=_TOPIC,
)
LICENSE_FILE_NAMES_LICENSES_OPEN: Final = Summary(
    template="FILE=%(file)s: licence file names licences but holds the text of "
    "none; none read from it, and none concluded",
    meaning="The same, where the SBOM concludes no licence. The author states "
    "it in project.license as an SPDX license expression (MIT OR Apache-2.0).",
    topic=_TOPIC,
)
LICENSE_FILE_BESIDE_MODEL: Final = Summary(
    template="FILE=%(file)s: licence file beside the model named, not read; it is "
    "when the directory is named and holds one model",
    meaning="An AI model file, or a directory that is one model, was named for the "
    "SBOM. A licence file beside it may be of something else, so only the "
    "licence that the model states is taken. Said for the first such file. Where "
    "the directory holds several models, neither way reads it: the publisher "
    "states the licence in the model file or its card.",
    topic="targets",
)
LICENSE_CARD_NOT_READ: Final = Summary(
    template="FILE=%(file)s: model card not read, which may state another licence "
    f"than %(expression)s, {NO_LICENCE}",
    meaning="The card of an AI model is there and could not be read, or its "
    "frontmatter could not, as the warning about it says why. The licence that the "
    "model file or a licence file states is declared and none is concluded.",
    topic="licences",
)
#: The lines with no code.
SUMMARIES: Final = (
    LICENSE_FILE_READ,
    LICENSE_FILE_AS_STATED,
    LICENSE_FILE_AS_ANOTHER,
    LICENSE_FILE_GPL_OF_LGPL,
    LICENSE_FILE_VALUE,
    LICENSE_FILE_PLACEHOLDER,
    LICENSE_FILE_NOT_TEXT,
    LICENSE_FILE_NO_LICENSE,
    LICENSE_FILE_NAMES_LICENSES,
    LICENSE_FILE_NAMES_LICENSES_OPEN,
    LICENSE_FILE_BESIDE_MODEL,
    LICENSE_CARD_NOT_READ,
)

#: What a file that leaves the licence open beside a stated one adds to its line.
_BLOCKS: Final = ", and none concluded beside %(expression)s"

LICENSE_TIE_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: matches several licences alike "
    "(%(licences)s); none read from it",
)
LICENSE_TIE_BLOCKS_LINE: Final = Line(
    level="INFO", template=LICENSE_TIE_LINE.template + _BLOCKS
)
LICENSE_TIE: Final = Message(
    code="license-ambiguous/tie",
    condition="ambiguous",
    lines=(LICENSE_TIE_LINE, LICENSE_TIE_BLOCKS_LINE, *TIE_FIELD_LINES),
    summary="The text of a licence file, or one that the metadata holds, matches "
    "several licences equally well, and no licence that the package states tells "
    "which.",
    did="Read no licence from the file. When the line says so, concluded none "
    "either: the file may be of another licence than the one named. Declared a "
    f"text of the metadata as a custom licence. {_ONCE}",
    effect="none",
    actor="none",
    advice=f"Nothing to do. If the package is under one of them, {_STATE_IT}.",
    subject_key="FILE",
    since=_SINCE,
)

#: Why a text is not the licence it is closest to: LicenseID does not find it
#: whole, or a word of it is another.
_NOT_WHOLE: Final = "whose whole text was not found in it"
_OTHER_WORDS: Final = "but %(word_change)s"

_NEAR_MISS: Final = (
    f"FILE=%(file)s: closest to %(nearest)s, {_NOT_WHOLE}; no licence read from it"
)
#: Where one is concluded all the same, or the package is a dependency.
LICENSE_NEAR_MISS_LINE: Final = Line(level="INFO", template=_NEAR_MISS)
#: The same, where the project has no concluded licence.
LICENSE_NEAR_MISS_OPEN_LINE: Final = Line(level="WARNING", template=_NEAR_MISS)
#: The same beside a licence stated, for which the file leaves none concluded.
LICENSE_NEAR_MISS_BLOCKS_OPEN_LINE: Final = Line(
    level="WARNING", template=_NEAR_MISS + _BLOCKS
)
#: The same of a dependency.
LICENSE_NEAR_MISS_BLOCKS_LINE: Final = Line(level="INFO", template=_NEAR_MISS + _BLOCKS)

_NEAR_MISS_TEXT: Final = (
    f"closest to %(nearest)s, {_NOT_WHOLE}; declared as %(expression)s"
)
#: The text of a metadata field, which is declared as it is written, where a
#: library caller concludes a licence.
LICENSE_NEAR_MISS_FIELD_LINE: Final = Line(
    level="INFO", template="FILE=%(file)s: %(field)s: " + _NEAR_MISS_TEXT
)
#: The same, where the project has no concluded licence.
LICENSE_NEAR_MISS_FIELD_OPEN_LINE: Final = Line(
    level="WARNING",
    template=LICENSE_NEAR_MISS_FIELD_LINE.template + ", none concluded",
)
#: The same of a dependency.
LICENSE_NEAR_MISS_PACKAGE_LINE: Final = Line(
    level="INFO",
    template="PACKAGE=%(package)s: %(field)s: " + _NEAR_MISS_TEXT + ", none concluded",
)
_NEAR_MISS_LINES: Final = (
    LICENSE_NEAR_MISS_OPEN_LINE,
    LICENSE_NEAR_MISS_BLOCKS_OPEN_LINE,
    LICENSE_NEAR_MISS_LINE,
    LICENSE_NEAR_MISS_BLOCKS_LINE,
    LICENSE_NEAR_MISS_FIELD_OPEN_LINE,
    LICENSE_NEAR_MISS_FIELD_LINE,
    LICENSE_NEAR_MISS_PACKAGE_LINE,
)
LICENSE_NEAR_MISS: Final = Message(
    code="license-ambiguous/near-miss",
    condition="ambiguous",
    lines=(
        *_NEAR_MISS_LINES,
        # the same, of a text found whole but for a word
        *(
            replace(
                line,
                template=line.template.replace(_NOT_WHOLE, _OTHER_WORDS),
                since="0.26.1",
            )
            for line in _NEAR_MISS_LINES
        ),
    ),
    summary="The text of a licence file, or one that the metadata holds "
    "(license.text, a wheel's METADATA), is closest to a listed licence, but "
    "is not its text: LicenseID does not find it whole, or finds it with other "
    "words, of which the line names the first. A term may be "
    "changed; or only a name is filled in or a word misspelt; or the file is "
    "another version, holds other licences too, or is a list of notices. "
    "The line names that licence, also when the "
    "package states it. A WARNING when the package then has no concluded "
    "licence, an INFO when it has one all the same, and for a dependency (said "
    "with -v only).",
    did="Read no licence from the file. When the line says so, concluded none "
    "beside the stated licence either, which stays declared: the file may hold "
    "other terms. Declared a text of the metadata as a custom licence, under a "
    f"LicenseRef- made from it, and concluded none. {_ONCE}",
    effect="weaker",
    actor="user",
    advice="Tell the user, for a WARNING, that the file is closest to the licence "
    "named, but not its text, with the words when the line names some, and that "
    "none is concluded. "
    "They compare the file with that licence's text: more words may differ. If "
    "no term differs, the "
    "author can add an SPDX-License-Identifier: line with its id at the top of "
    "the file, which decides alone. If a change is not meant, they restore the "
    "original; if it is, the licence is another one, stated with a LicenseRef- id in "
    "project.license and in such a line. A text of the metadata "
    "is replaced by the id there. Do not judge whether the words change a term, "
    "and do not choose a licence for them. For an INFO there is nothing to do.",
    subject_key="FILE",
    since=_SINCE,
)

LICENSE_UNREADABLE: Final = Message(
    code="license-unreadable",
    condition="unreadable",
    lines=(
        Line(
            level="WARNING",
            template="FILE=%(file)s: licence file is not plain UTF-8 text; no "
            f"licence read from it, {NO_LICENCE}",
        ),
    ),
    summary="A licence file of the package or of a dependency is a PDF, an RTF or "
    "another binary file, or text in another encoding (UTF-16), and LicenseID "
    "finds no licence in it. One in Latin-1 whose text is found is read.",
    did="Read no licence from it and concluded none: a stated licence stays "
    f"declared, but the file may state another. {_ONCE}",
    effect="weaker",
    actor="user",
    advice="Tell the user which file it is. They save its text as "
    "plain UTF-8 (a .txt or .md file) and generate again. "
    f"Do not convert or replace the file for them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.26.1",
)

LICENSE_CUSTOM_TEXT_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: no known licence's text; declared as "
    "%(expression)s, none concluded",
)
#: The same, declared by a ``file`` table, where a library caller concludes a
#: licence.
LICENSE_CUSTOM_TEXT_CONCLUDED_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: no known licence's text; declared as %(expression)s",
)
#: One beside a file that is read as a licence.
LICENSE_CUSTOM_TEXT_BLOCKS_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: no known licence's text; none read from it" + _BLOCKS,
)
#: The same where it leaves a project or an AI model with none concluded.
LICENSE_CUSTOM_TEXT_BLOCKS_OPEN_LINE: Final = Line(
    level="WARNING",
    template=LICENSE_CUSTOM_TEXT_BLOCKS_LINE.template,
    since="0.26.1",
)
LICENSE_CUSTOM_TEXT: Final = Message(
    code="license-ambiguous/custom-text",
    condition="ambiguous",
    lines=(
        LICENSE_CUSTOM_TEXT_LINE,
        LICENSE_CUSTOM_TEXT_CONCLUDED_LINE,
        LICENSE_CUSTOM_TEXT_BLOCKS_LINE,
        LICENSE_CUSTOM_TEXT_BLOCKS_OPEN_LINE,
    ),
    summary="A licence file holds a text of its own, no licence LicenseID "
    "knows (a company's terms). It is the licence when license.file names it or "
    "nothing else states one: no metadata, no other file, not the PyPI record "
    "of a dependency. Beside a stated licence it may be further terms, unless it "
    "names that one, and restricts nothing.",
    did="Declared the text as a custom licence, under a LicenseRef- made from "
    "it, and concluded none. When none is read from it: declared the licence that "
    f"another source states, and concluded none, for either may apply. {_ONCE}",
    effect="weaker",
    actor="user",
    advice="Tell the user, for a WARNING, which file it is. Do not choose: only the "
    "publisher can. For an INFO, nothing to do; if the text is a listed "
    f"licence in other words, {_STATE_IT}.",
    subject_key="FILE",
    since=_SINCE,
)

_LFS: Final = (
    "FILE=%(file)s: Git LFS pointer, not the licence text; no licence read from it"
)
_LFS_PULL: Final = "run 'git lfs pull' and generate again"
_LFS_CLONE: Final = "clone with git lfs, then run on the directory"
#: The project's own ``CITATION.cff`` that is a pointer, in a checkout.
LICENSE_LFS_LINE: Final = Line(
    level="WARNING",
    template=f"{_LFS}; {_LFS_PULL}",
)
#: The same in a Git URL's temporary clone.
LICENSE_LFS_CLONE_LINE: Final = Line(
    level="WARNING",
    template=f"{_LFS}; {_LFS_CLONE}",
)
#: The same two of a licence file of the project.
LICENSE_LFS_OPEN_LINE: Final = Line(
    level="WARNING",
    template=f"{_LFS}, {NO_LICENCE}; {_LFS_PULL}",
    since="0.26.1",
)
LICENSE_LFS_CLONE_OPEN_LINE: Final = Line(
    level="WARNING",
    template=f"{_LFS}, {NO_LICENCE}; {_LFS_CLONE}",
    since="0.26.1",
)
#: The same shipped in the sdist or wheel that the SBOM is of, or a dependency.
LICENSE_LFS_SHIPPED_OPEN_LINE: Final = Line(
    level="WARNING", template=f"{_LFS}, {NO_LICENCE}", since="0.26.1"
)
#: The same where it does not leave the licence open, as of a ``CITATION.cff``.
LICENSE_LFS_SHIPPED_LINE: Final = Line(
    level="INFO",
    template=_LFS,
)
LICENSE_LFS_POINTER: Final = Message(
    code="license-lfs-pointer",
    condition="lfs-pointer",
    lines=(
        LICENSE_LFS_OPEN_LINE,
        LICENSE_LFS_CLONE_OPEN_LINE,
        LICENSE_LFS_SHIPPED_OPEN_LINE,
        LICENSE_LFS_LINE,
        LICENSE_LFS_CLONE_LINE,
        LICENSE_LFS_SHIPPED_LINE,
    ),
    summary="A licence file (LICENSE, CITATION.cff) is a Git LFS pointer: its text "
    "is not in the checkout, or an sdist, a wheel or an installed dependency was "
    "shipped so: a WARNING. An INFO for one shipped so that leaves the licence as "
    "it is (a CITATION.cff; of a dependency, with -v only).",
    did="Read no licence and no copyright notice from it. When the line says "
    "so, concluded no licence: a stated one stays declared, but the file may "
    f"state another. Else the other sources of the licence decide. {_ONCE}",
    effect="weaker",
    actor="user",
    advice="Tell the user the SBOM's licence was made without that file. They "
    "run 'git lfs pull' in the checkout (for a Git URL: clone it with Git LFS "
    "and run Pitloom on that directory) and generate again. For a file shipped "
    "so there is nothing to run: its author builds the package from a "
    "checkout with the text. Do not pull or "
    f"clone for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

ENTRIES: Final = (
    LICENSE_TIE,
    LICENSE_NEAR_MISS,
    LICENSE_UNREADABLE,
    LICENSE_CUSTOM_TEXT,
    LICENSE_LFS_POINTER,
)
