# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The family of the message reference page "Provenance claims" (``claims``
in :data:`~pitloom.messages.TOPIC_TITLES`): what a library caller or a
fragment states of a claim that breaks a rule of one.

Also a claim whose tool has no version to name.

See also: :mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

__all__ = [
    "AGREEING_SOURCE_LINE",
    "CLAIM_INVALID_AGREEING_SOURCE",
    "CLAIM_INVALID_ENTRY",
    "CLAIM_INVALID_REASON_CLASS",
    "CLAIM_INVALID_RECORD",
    "CLAIM_INVALID_SOURCE_OUTCOME",
    "ENTRIES",
    "ENTRY_BROKEN_LINE",
    "ENTRY_CONTRADICTS_LINE",
    "ENTRY_NO_CLAIM_LINE",
    "REASON_CLASS_BROKEN_LINE",
    "RECORD_BROKEN_LINE",
    "SOURCE_OUTCOME_BROKEN_LINE",
    "TOOL_VERSION_UNREADABLE",
    "TOOL_VERSION_UNREADABLE_LINE",
]

#: A source listed as agreeing with a claim Pitloom did not write.
AGREEING_SOURCE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(claim_field)s: a source listed as agreeing breaks "
    "a rule (%(broken_rules)s); left out of the list",
)
CLAIM_INVALID_AGREEING_SOURCE: Final = Message(
    code="claim-invalid/agreeing-source",
    condition="invalid",
    lines=(AGREEING_SOURCE_LINE,),
    summary="A claim from a library caller or an SBOM fragment has, or would "
    "give, a source listed as agreeing that breaks a rule of a claim: an AI "
    "agent that declares the value (asserter-basis-pair), or a source with no "
    "name (source-missing), say.",
    did="Left that source out of the list of sources that agree; the claim, "
    "and the record that holds it, are kept. Said once for each file, field "
    "and set of rules, however many sources are left out.",
    effect="thinner",
    actor="user",
    advice="Tell the user which file and field the line names. The source is "
    "listed once the claim it comes from, the library caller's or the "
    "fragment's, keeps the rules the line names. Do not change the file for "
    f"them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)

#: A source outcome a library caller set that breaks a rule.
SOURCE_OUTCOME_BROKEN_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: source outcome breaks a rule (%(broken_rules)s); "
    "written as given",
)
CLAIM_INVALID_SOURCE_OUTCOME: Final = Message(
    code="claim-invalid/source-outcome",
    condition="invalid",
    lines=(SOURCE_OUTCOME_BROKEN_LINE,),
    summary="A source outcome of a model or dataset, set by a library caller, "
    "breaks a rule of a source outcome: a reason that is not one of the "
    "outcome's (reason-not-of-outcome), say. Pitloom writes none that does.",
    did="Wrote the outcome in the SBOM as given.",
    effect="none",
    actor="user",
    advice="Tell the user which file's source outcome breaks a rule. The code "
    "that sets `source_outcome` gives an outcome and a reason that go "
    "together. Do not edit the SBOM for them.",
    subject_key="FILE",
    since="0.26.0",
)

#: A claim a library caller set that another is to be written from.
ENTRY_BROKEN_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: %(claim_field)s: a provenance entry breaks a rule "
    "(%(broken_rules)s); no SBOM is written",
)
#: An entry a library caller set that is no claim (free text).
ENTRY_NO_CLAIM_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: %(claim_field)s: a provenance entry is not a "
    "claim; no SBOM is written; make it with pitloom.core.claim.claim_text()",
)
#: A claim of a licence whose value is another licence.
ENTRY_CONTRADICTS_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: %(claim_field)s: the provenance entry states "
    "%(claimed_license)s, the licence given is %(license)s; no SBOM is written",
)
CLAIM_INVALID_ENTRY: Final = Message(
    code="claim-invalid/entry",
    condition="invalid",
    lines=(ENTRY_BROKEN_LINE, ENTRY_NO_CLAIM_LINE, ENTRY_CONTRADICTS_LINE),
    summary="A provenance entry set by a library caller is free text, not a claim. "
    "Or a claim it set, which Pitloom writes other claims from (of a licence, a "
    "dependency list, a URL, a size, several base models), breaks a rule: an AI "
    "agent that declares the value (asserter-basis-pair), or a claim with no "
    "source (source-missing). Or the "
    "claim of a licence states another licence than the one the caller gave.",
    did="Stopped without writing the SBOM.",
    effect="not-written",
    actor="user",
    advice="Tell the user which field and rule the line names. The code that "
    "sets `provenance` gives a claim that keeps the rule and is of the value "
    "given (`claim_text(Claim(...))` of `pitloom.core.claim`, the caller's own "
    "words as its `note`), or no entry. "
    f"Do not edit the SBOM for them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)

#: A conflict a library caller's claims make no whole record of.
RECORD_BROKEN_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: %(claim_field)s: conflict record breaks its "
    "rules (%(broken_rules)s); not written",
)
CLAIM_INVALID_RECORD: Final = Message(
    code="claim-invalid/record",
    condition="invalid",
    lines=(RECORD_BROKEN_LINE,),
    summary="Two sources of a package state different values of a field that is "
    "not its licence, and no whole conflict record can be made of them. What a "
    "library caller gave is the cause: a provenance entry of several claims, "
    "or none, for one value (not-one-claim), or a record in `field_conflicts` "
    "that breaks a rule. No file Pitloom reads gives such a record.",
    did="Left the record out: the SBOM has the value kept and its claim, and "
    "does not say that the sources disagree.",
    effect="thinner",
    actor="user",
    advice="Tell the user which package and field have a conflict the SBOM does "
    "not record, and the rules the line names. The code that sets `provenance` "
    "or `field_conflicts` gives one whole claim for each value. Do not change "
    "the value for it.",
    subject_key="PACKAGE",
    since="0.26.0",
)

#: A tool that made a claim, installed with no version to read.
TOOL_VERSION_UNREADABLE_LINE: Final = Line(
    level="WARNING",
    template="%(module)s version could not be read; provenance names the tool "
    "without it",
)
TOOL_VERSION_UNREADABLE: Final = Message(
    code="tool-version-unreadable",
    condition="unreadable",
    lines=(TOOL_VERSION_UNREADABLE_LINE,),
    summary="The library that matched a value (licenseid, for a licence text) "
    "is installed without package metadata that states its version: a broken "
    "or repackaged install.",
    did="Recorded the value, with the library's name alone as the Tool of its "
    "provenance. Said once for each library.",
    effect="thinner",
    actor="user",
    advice="Tell the user which library has no readable version, so the SBOM "
    "does not say which release matched the value. They reinstall it where "
    f"Pitloom runs and generate again. Do not install anything for them; {ASK_FIRST}",
    since="0.26.0",
)

#: A reason class, beside a reason Pitloom did not write, that breaks a rule.
REASON_CLASS_BROKEN_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: a reason class breaks a rule (%(broken_rules)s); "
    "the class is ignored",
)
CLAIM_INVALID_REASON_CLASS: Final = Message(
    code="claim-invalid/reason-class",
    condition="invalid",
    lines=(REASON_CLASS_BROKEN_LINE,),
    summary="A claim, source outcome or conflict record of an SBOM fragment, "
    "or a claim of a library caller, has a reason with no class or another "
    "one (reason-class-missing, reason-class-wrong), a class with no reason "
    "(reason-class-without-reason), or a class that cannot be read, being "
    "no text or given twice (reason-class-malformed).",
    did="Ignored the class; it costs nothing else of what holds it. A claim "
    "or record Pitloom writes anew takes the class of its reason.",
    effect="none",
    actor="user",
    advice="Tell the user which file the line names. The tool that writes "
    "the fragment, or the code that sets the claim, gives each reason its "
    f"class. Do not change the file for them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)

ENTRIES: Final = (
    CLAIM_INVALID_AGREEING_SOURCE,
    CLAIM_INVALID_ENTRY,
    CLAIM_INVALID_RECORD,
    CLAIM_INVALID_SOURCE_OUTCOME,
    CLAIM_INVALID_REASON_CLASS,
    TOOL_VERSION_UNREADABLE,
)
