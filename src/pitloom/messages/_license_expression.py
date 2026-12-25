# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A declared licence value that is not an SPDX license expression as
written: ``license-expression-malformed`` (LicenseID cannot parse it),
``license-expression-invalid`` (it names no licence LicenseID knows) and
``license-expression-invalid/resolved`` (LicenseID reads one in it); and
the licence the classifiers state: ``license-ambiguous`` (several
classifiers) and ``license-conflict`` (classifiers beside an SPDX
``license``); and a licence file that is only a notice of a licence
nothing stated agrees with, ``license-ambiguous/notice``, or that holds
several licences, ``license-ambiguous/several-texts``.

See also: :mod:`pitloom.messages._license_say` (the helpers),
:mod:`pitloom.extract._license_classify` and
:mod:`pitloom.extract._license_resolve` (the reading).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.25.0"

#: Where a value read as an SPDX license expression only comes from.
_SPDX_ONLY_FIELDS: Final = (
    "PEP 639 project.license, Core Metadata License-Expression, a file's "
    "SPDX-License-Identifier tag, GGUF general.license, a PyPI record's "
    "license_expression"
)
#: What a value of each refusal looks like, for the summaries.
_LOOKS_LIKE: Final = (
    "A licence value that looks like an SPDX license expression (an operator "
    "or a parenthesis, and a word LicenseID reads as a licence id), or any "
    f"value in a field that holds an expression only ({_SPDX_ONLY_FIELDS}), "
)
#: What every refusal does.
_RECORDED_AS_TEXT: Final = (
    "Recorded the value as licence text, not as an expression, and went on; "
    "said once per value per process."
)
#: What the user does not let an agent do.
_NO_EDIT: Final = f"Do not edit the project for them; {ASK_FIRST}"

#: The value, read where a licence text may also stand.
MALFORMED_LINE: Final = Line(
    level="WARNING",
    template="LICENSE=%(license)s: malformed SPDX license expression "
    "(%(license_reason)s); recorded as licence text",
)
#: The value, read from a field that holds an expression only.
MALFORMED_FIELD_LINE: Final = Line(
    level="WARNING",
    template=f"FIELD=%(field)s {MALFORMED_LINE.template}",
)

LICENSE_EXPRESSION_MALFORMED: Final = Message(
    code="license-expression-malformed",
    condition="malformed",
    lines=(MALFORMED_LINE, MALFORMED_FIELD_LINE),
    summary=f"{_LOOKS_LIKE}has a syntax LicenseID cannot parse: an operator "
    "with no operand on one side (MIT OR), a parenthesis without its match. "
    "The reason in brackets is LicenseID's.",
    did=_RECORDED_AS_TEXT,
    effect="weaker",
    actor="user",
    advice="Tell the user which value, as the line shows it, is not a "
    "well-formed SPDX license expression, and that the SBOM holds it as "
    "licence text. They fix the operator syntax in the source (an operand on "
    "each side of AND, OR and WITH, matched parentheses) and generate "
    f"again. {_NO_EDIT}",
    subject_key="LICENSE",
    since=_SINCE,
)

#: The value, read where a licence text may also stand.
INVALID_LINE: Final = Line(
    level="WARNING",
    template="LICENSE=%(license)s: not a valid SPDX license expression "
    "(%(license_reason)s); recorded as licence text",
)
#: The value, read from a field that holds an expression only.
INVALID_FIELD_LINE: Final = Line(
    level="WARNING",
    template="FIELD=%(field)s LICENSE=%(license)s: not read as an SPDX license "
    "expression (%(license_reason)s); recorded as licence text",
)

LICENSE_EXPRESSION_INVALID: Final = Message(
    code="license-expression-invalid",
    condition="invalid",
    lines=(INVALID_LINE, INVALID_FIELD_LINE),
    summary=f"{_LOOKS_LIKE}names no licence LicenseID knows: an operand not "
    "on the SPDX License List (Acme-Terms, MIT OR Foo, Apache-2.0 WITH Bar, a "
    "WITH with no exception after it, read as a name), "
    "or, in a field that holds an expression only, a value on more than one "
    "line or longer than 200 characters (a licence text). The reason in "
    "brackets says which.",
    did=_RECORDED_AS_TEXT,
    effect="weaker",
    actor="user",
    advice="Tell the user which value, as the line shows it, names no SPDX "
    "licence, and that the SBOM holds it as licence text. They write an id on "
    "the SPDX License List, or a LicenseRef- for a licence that is not on "
    "it, and move a licence text to a licence file (PEP 639 license-files), "
    f"then generate again. {_NO_EDIT}",
    subject_key="LICENSE",
    since=_SINCE,
)

#: LicenseID's reading of the value.
RESOLVED_LINE: Final = Line(
    level="INFO",
    template="LICENSE=%(license)s: read as %(expression)s (%(steps)s)",
)
#: The same, for a value read from a named field.
RESOLVED_FIELD_LINE: Final = Line(
    level="INFO", template=f"FIELD=%(field)s {RESOLVED_LINE.template}"
)

LICENSE_EXPRESSION_RESOLVED: Final = Message(
    code="license-expression-invalid/resolved",
    condition="invalid",
    lines=(RESOLVED_LINE, RESOLVED_FIELD_LINE),
    summary="A declared licence value is not an SPDX license expression as "
    "written, and LicenseID reads one in it beyond a change of form: a "
    "re-spelt id (Apache2), a listed licence name (MIT License), a licence "
    'URL, a separator (MIT/Apache-2.0), a stated "or later", a deprecated '
    "id reached by a re-spelling (GPLv3). The steps in brackets are "
    "LicenseID's. A change of form only (case, spacing, a + written as "
    "-or-later) is said at DEBUG, with no code. The name of a License :: "
    "classifier is not said: its licence is what the classifier means.",
    did="Read the value as that expression. When it is the licence the "
    "package states (not a classifier set that an earlier field beats), the "
    "SBOM records the expression and its provenance keeps the value as "
    "written and LicenseID's steps. "
    "Said once per value per process.",
    effect="none",
    actor="none",
    advice="Nothing to do: the SBOM records LicenseID's reading and its "
    "provenance keeps the value as written. If the reading is not what the "
    "author meant, they write the SPDX expression in the source.",
    subject_key="LICENSE",
    since=_SINCE,
)

#: The classifiers.
AMBIGUOUS_LINE: Final = Line(
    level="WARNING",
    template="CLASSIFIERS=%(classifiers)s: several licence classifiers, which do "
    "not say whether all apply or one may be chosen; each declared, none concluded",
    since="0.26.0",
)

#: The classifiers, and the licence *expression* a free-text licence field
#: states, which is only part of them.
AMBIGUOUS_FIELD_LINE: Final = Line(
    level="WARNING",
    template="CLASSIFIERS=%(classifiers)s: several licence classifiers, of which "
    "the licence field names only %(expression)s; each declared, none concluded",
    since="0.26.0",
)

#: The classifiers of a source that another goes before, and the licence
#: declared, *expression*.
AMBIGUOUS_PASSED_LINE: Final = Line(
    level="INFO",
    template="CLASSIFIERS=%(classifiers)s: several licence classifiers, left out "
    "beside %(expression)s, which does not name all of them",
    since="0.26.0",
)

LICENSE_AMBIGUOUS: Final = Message(
    code="license-ambiguous",
    condition="ambiguous",
    lines=(AMBIGUOUS_LINE, AMBIGUOUS_FIELD_LINE, AMBIGUOUS_PASSED_LINE),
    summary="A package's licence comes from its License :: trove classifiers "
    "(no licence field states one), and they name several licences, or its "
    "free-text licence field (License: in core metadata, project.license.text) "
    "names only part of what they do: MIT beside the MIT and ISC "
    "classifiers. Classifiers cannot say whether every licence applies (AND) "
    "or the licences offer a choice (OR).",
    did="Declared each licence on its own, a name LicenseID reads as one id "
    "as that id, and concluded none; said once per set of classifiers per "
    "process. The INFO line: another statement gives the licence, which "
    "stays declared and can be concluded.",
    effect="weaker",
    actor="user",
    advice="Tell the user that the SBOM lists each licence and does not say "
    "how they combine. The project states its licence as an SPDX license expression in "
    "project.license (PEP 639) and generates again; for a dependency, its "
    f"maintainers do. {_NO_EDIT}",
    subject_key="CLASSIFIERS",
    since=_SINCE,
)

#: Where a package or model states its own licence as an SPDX expression.
_STATED_IN: Final = (
    "its metadata as an SPDX license expression (project.license, PEP 639, "
    "for a project; License-Expression for a distribution; the license key "
    "of a Hugging Face model card)"
)

#: The licence file, and the licence its notice names.
NOTICE_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: only a notice or fragment of %(expression)s; not "
    "concluded without a stated licence that agrees",
)

#: The same, a notice that says other details than the licence stated (a
#: later version): the SBOM then concludes none.
NOTICE_BLOCKS_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: only a notice or fragment of %(nearest)s; not "
    "concluded, and none concluded beside %(expression)s",
    since="0.26.0",
)

LICENSE_NOTICE: Final = Message(
    code="license-ambiguous/notice",
    condition="ambiguous",
    lines=(NOTICE_LINE, NOTICE_BLOCKS_LINE),
    summary="A licence file holds only a notice or a fragment of the licence "
    "LicenseID ranks first (under 0.8 of that licence's text): a header "
    "that points to the licence (the Apache 2.0 notice) or a sentence of "
    "it, beside other words (a project's or a dependency's file that holds "
    "nothing more, but for copyright lines, declares the licence). Such a file "
    "names that licence only when the package states it or a licence with the "
    "same text; here it states none, or another.",
    did="Concluded no licence from the file; read the next licence file. A "
    "line that says so concluded none beside the stated licence either: the "
    "notice names another. Where a project or a dependency declares another "
    "licence, its conflict record lists the one the notice names as passed "
    "over. Said once per file, text and outcome per process.",
    effect="none",
    actor="none",
    advice="Nothing to do: a notice points to a licence and is not its "
    "text, so the SBOM concludes none from it. If the package or model is "
    f"under that licence, its author states it in {_STATED_IN}, and the "
    "SBOM then records that licence.",
    subject_key="FILE",
    since="0.25.2",
)

#: The licence file, and the licences it holds.
SEVERAL_TEXTS_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: holds several licences (%(licences)s); none "
    "concluded from it",
)

#: The same beside a licence stated: the SBOM then concludes none.
SEVERAL_TEXTS_BLOCKS_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: holds several licences (%(licences)s); none "
    "concluded from it, nor beside %(expression)s",
    since="0.26.0",
)

LICENSE_SEVERAL_TEXTS: Final = Message(
    code="license-ambiguous/several-texts",
    condition="ambiguous",
    lines=(SEVERAL_TEXTS_LINE, SEVERAL_TEXTS_BLOCKS_LINE),
    summary="A licence file holds the whole texts of several licences (the "
    "project's own, then a bundled library's), or a notice of the licence "
    "LicenseID ranks first beside the whole text of another "
    "(python-dateutil's Apache 2.0 notice, then the BSD-3-Clause text). Its "
    "closest match is only one of them, "
    "and the texts do not say whether they combine with AND or OR.",
    did="Concluded no licence from the file, stated or not, and read no "
    "licence file after it. A line that says so concluded none beside the "
    "stated licence either. Said once per file, text and outcome per process.",
    effect="none",
    actor="none",
    advice="Nothing to do: the SBOM keeps the licence the package states "
    "and concludes none from the file. If the package or model is under "
    f"several licences, its author states them in {_STATED_IN}.",
    subject_key="FILE",
    since="0.25.2",
)

#: The pyproject.toml declaring both, of the same licence.
CONFLICT_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: an SPDX license expression and License :: "
    "classifiers both state a licence; kept the expression, dropped the "
    "classifiers (PEP 639 transitional state)",
)

_DIFFERS: Final = (
    "the SPDX license expression %(expression)s does not name the licence of "
    "the classifiers %(classifiers)s; kept the expression, dropped the classifiers"
)
#: The same, where *classifiers* name a licence that *expression* does not, or
#: that Pitloom cannot tell it does.
CONFLICT_DIFFERS_LINE: Final = Line(
    level="WARNING", template=f"FILE=%(file)s: {_DIFFERS}", since="0.26.0"
)
#: The same for a dependency, *package*, by its metadata.
PACKAGE_CONFLICT_DIFFERS_LINE: Final = Line(
    level="WARNING", template=f"PACKAGE=%(package)s: {_DIFFERS}", since="0.26.0"
)

LICENSE_CONFLICT: Final = Message(
    code="license-conflict",
    condition="conflict",
    lines=(CONFLICT_LINE, CONFLICT_DIFFERS_LINE, PACKAGE_CONFLICT_DIFFERS_LINE),
    summary="A pyproject.toml declares project.license as an SPDX license "
    "expression (PEP 639) and also License :: trove classifiers that state "
    "the same licence, which PEP 639 forbids and pyproject-metadata refuses. A "
    "project moving to PEP 639 often declares both. The line that names the "
    "classifiers: beside such an expression (License-Expression in core "
    "metadata too) they name a licence that it does not, or that may be "
    "another (LicenseRef-Acme beside BSD); PACKAGE= for a dependency.",
    did="Left the License :: classifiers out; the SBOM states the "
    "expression, and the provenance of the licence names the classifiers "
    "of another licence (Note).",
    effect="none",
    actor="user",
    advice="Tell the user that the SBOM states project.license and leaves "
    "out the License :: classifiers, as PEP 639 asks; the line goes once "
    "they remove the classifiers from pyproject.toml. Where the line names the "
    "classifiers, ask first which licence is right: one is out of date. For a "
    f"dependency, its maintainers correct it. {_NO_EDIT}",
    subject_key="FILE",
    since=_SINCE,
)

ENTRIES: Final = (
    LICENSE_EXPRESSION_MALFORMED,
    LICENSE_EXPRESSION_INVALID,
    LICENSE_EXPRESSION_RESOLVED,
    LICENSE_AMBIGUOUS,
    LICENSE_NOTICE,
    LICENSE_SEVERAL_TEXTS,
    LICENSE_CONFLICT,
)
