# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment's provenance records the merge does not take as they are
(``fragment-invalid/provenance``): a run record that breaks its own rules
(not adopted), one whose scope names elements outside its fragment (they
get no default from it), a ``fields`` statement holding a key its
schema has not (not read), and a list of source outcomes that breaks the
grammar or the rules of an outcome (dropped from its statement); and what
a later Pitloom wrote that this one does not know, a setting of a run
record (``fragment-unsupported/setting``, kept as written), a default of a
field (``fragment-unsupported/default``, left out) and a word of a closed
list (``fragment-unsupported/word``, kept as written unless what held it was
superseded). Also a claim string in a comment that ``loom
fragment validate`` cannot read (``fragment-invalid/claim-string``).

See also: :mod:`pitloom.messages._fragments_say` (its helpers),
:mod:`pitloom.assemble.spdx3._run_record_merge` (the caller)
and :mod:`pitloom.messages._fragments_merge` (the other merge lines).
The claim strings are read by :mod:`pitloom.cli.commands._fragment_claims`.
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._fragments import MERGE_PREFIX
from pitloom.messages._types import ASK_FIRST, Line, Message

#: The most setting names a line lists.
SHOWN_SETTINGS: Final = 10

#: Every line's start: the prefix, the fragment's file and the element.
_ELEMENT: Final = f"{MERGE_PREFIX}FILE=%(file)s ELEMENT=%(spdx_id)s: "

#: A run record that breaks its rules (a ``scope`` missing among them):
#: not adopted.
RUN_RECORD_MALFORMED_LINE: Final = Line(
    level="WARNING",
    template=f"{_ELEMENT}run record malformed; not adopted, no default "
    "reaches its run's elements",
    since="0.26.0",
)
#: A run record whose scope names elements outside its fragment.
RUN_RECORD_OUTSIDE_LINE: Final = Line(
    level="WARNING",
    template=f"{_ELEMENT}run record names %(number)s element(s) outside its "
    "fragment; no default reaches them from it",
    since="0.26.0",
)
#: A run record whose scope reaches none of its fragment's hashed files
#: or models, while the fragment has some and no other record of it reaches
#: one either (a merged SBOM's own record reaches none, by design).
RUN_RECORD_EMPTY_LINE: Final = Line(
    level="WARNING",
    template=f"{_ELEMENT}run record reaches none of its fragment's "
    "%(number)s hashed element(s); no default reaches them",
    since="0.26.0",
)
#: A ``fields`` statement with a key its schema has not.
STATEMENT_KEY_UNKNOWN_LINE: Final = Line(
    level="WARNING",
    template=f"{_ELEMENT}provenance statement holds a key its schema has not; not read",
    since="0.26.0",
)

#: The ``source_outcome`` lists of a fragment's ``fields`` statements
#: that break the grammar or the rules of a source outcome: dropped, the
#: rest of each statement kept. Said once per fragment, naming the first
#: statement (by id) and how many there are.
SOURCE_OUTCOME_INVALID_LINE: Final = Line(
    level="WARNING",
    template=f"{_ELEMENT}source outcomes malformed in %(number)s provenance "
    "statement(s) of the fragment; dropped from each, the rest kept",
    since="0.26.0",
)

FRAGMENT_INVALID_PROVENANCE: Final = Message(
    code="fragment-invalid/provenance",
    condition="invalid",
    lines=(
        RUN_RECORD_MALFORMED_LINE,
        RUN_RECORD_OUTSIDE_LINE,
        RUN_RECORD_EMPTY_LINE,
        STATEMENT_KEY_UNKNOWN_LINE,
        SOURCE_OUTCOME_INVALID_LINE,
    ),
    summary="A provenance record of an SBOM fragment breaks the rules of "
    "its schema: a run record with an unknown key, a setting's value or a "
    "default Pitloom does not write, or a scope naming elements of another "
    "fragment, or scopes none of which reaches a hashed file or model of the "
    "fragment; a fields statement with a key its schema has not; or a list of "
    "source outcomes that is not a list of distinct, valid outcome strings.",
    did="Did not take the record as it is: a malformed run record is left "
    "out, so no default reaches the elements of its run; a scope reaches "
    "only its own fragment's elements; a statement with an unknown key is "
    "kept but not read; a malformed list of source outcomes is dropped from "
    "its statement, the rest of the statement kept.",
    effect="thinner",
    actor="user",
    advice="Tell the user which fragment's record is malformed, as the line "
    "says. They generate the fragment again with Pitloom rather than edit "
    "its provenance records by hand. Do not edit the fragment for them; "
    f"{ASK_FIRST}",
    subject_key="ELEMENT",
    since="0.26.0",
)

#: A claim string in a comment of a checked document that does not read.
#: Said once per file, naming the first element and how many there are.
CLAIM_UNREAD_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s ELEMENT=%(spdx_id)s: a claim string in a comment "
    "cannot be read (%(error)s), %(number)s such string(s) in the file; "
    "correct the comment",
    since="0.26.0",
)

FRAGMENT_INVALID_CLAIM: Final = Message(
    code="fragment-invalid/claim-string",
    condition="invalid",
    lines=(CLAIM_UNREAD_LINE,),
    summary="'loom fragment validate' found a comment line starting 'Source: ', "
    "with a Kind, Asserter, Basis or Role segment, that Pitloom "
    "cannot read as a claim string: another segment with an unknown key, a "
    "value outside its list, a '|' not between two segments, or a repeated "
    "key.",
    did="Checked the document as usual: this line changes neither the result "
    "nor the exit status. The comment is kept as written.",
    effect="none",
    actor="user",
    advice="Tell the user which comment does not read, as the line says. A "
    "claim string is 'Key: value' segments joined by ' | ', such as 'Source: "
    "README.md | Kind: card'; free text goes in a last 'Note: ' segment. Do "
    f"not edit the file for them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)

#: Settings of a run record a later Pitloom added: a new setting keeps
#: the schema's version, so the record is adopted.
SETTINGS_UNKNOWN_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}run record adopted; kept as written %(number)s "
    "setting(s) this version does not know: %(entries)s",
)
#: The same, over :data:`SHOWN_SETTINGS` settings: the first are named.
SETTINGS_UNKNOWN_MANY_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}run record adopted; kept as written %(number)s "
    "setting(s) this version does not know, among them: %(entries)s",
)

FRAGMENT_UNSUPPORTED_SETTING: Final = Message(
    code="fragment-unsupported/setting",
    condition="unsupported",
    lines=(SETTINGS_UNKNOWN_LINE, SETTINGS_UNKNOWN_MANY_LINE),
    summary="The run record of an SBOM fragment holds a setting this version "
    "of Pitloom does not know: usually a later version wrote the fragment.",
    did="Adopted the record and kept the setting as written; the record's "
    "other settings and its defaults are read as usual.",
    effect="none",
    actor="none",
    advice="Nothing to do. A Pitloom as new as the one that wrote the "
    "fragment knows the setting.",
    subject_key="ELEMENT",
    since="0.26.0",
)

#: Defaults of a run record for fields this version does not know, left out
#: of the merged record. Said once per fragment, naming the first record (by
#: id).
DEFAULTS_UNKNOWN_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}run record adopted; left out %(number)s default(s) "
    "this version does not know: %(entries)s",
)
#: The same, over :data:`SHOWN_SETTINGS` defaults: the first are named.
DEFAULTS_UNKNOWN_MANY_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}run record adopted; left out %(number)s default(s) "
    "this version does not know, among them: %(entries)s",
)

FRAGMENT_UNSUPPORTED_DEFAULT: Final = Message(
    code="fragment-unsupported/default",
    condition="unsupported",
    lines=(DEFAULTS_UNKNOWN_LINE, DEFAULTS_UNKNOWN_MANY_LINE),
    summary="A run record of an SBOM fragment holds a default for a field that "
    "this version of Pitloom knows no default of: usually a later version wrote "
    "the fragment.",
    did="Adopted the record without that default; its settings and other "
    "defaults are read as usual. In the merged SBOM, a value of such a field "
    "with no entry of its own has no default, so the SBOM does not say where it "
    "came from. When no default is left for the hashes of files and models, "
    "[fragment-invalid/provenance] says so too. The fragment's file is not "
    "changed.",
    effect="thinner",
    actor="none",
    advice="Nothing to do. To keep such a default, merge the fragments with a "
    "Pitloom as new as the one that wrote them.",
    subject_key="ELEMENT",
    since="0.26.0",
)

#: Words of a closed list a later Pitloom added, in the merged document as
#: written. Said once per fragment, naming the first element (by id).
WORDS_UNKNOWN_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}provenance merged; kept as written %(number)s word(s) "
    "this version does not know: %(entries)s",
)
#: The same, over :data:`SHOWN_SETTINGS` words: the first are named.
WORDS_UNKNOWN_MANY_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}provenance merged; kept as written %(number)s word(s) "
    "this version does not know, among them: %(entries)s",
)
#: Such words in provenance that the merge supersedes, whatever its words:
#: they are not in the merged document.
WORDS_SUPERSEDED_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}provenance superseded in the merge; %(number)s word(s) "
    "this version does not know went with it: %(entries)s",
)
#: The same, over :data:`SHOWN_SETTINGS` words: the first are named.
WORDS_SUPERSEDED_MANY_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}provenance superseded in the merge; %(number)s word(s) "
    "this version does not know went with it, among them: %(entries)s",
)

FRAGMENT_UNSUPPORTED_WORD: Final = Message(
    code="fragment-unsupported/word",
    condition="unsupported",
    lines=(
        WORDS_UNKNOWN_LINE,
        WORDS_UNKNOWN_MANY_LINE,
        WORDS_SUPERSEDED_LINE,
        WORDS_SUPERSEDED_MANY_LINE,
    ),
    summary="A claim, source outcome or conflict record of an SBOM fragment "
    "holds a word of a closed list (a reason, a technique, a candidate "
    "status or another) that this version of Pitloom does not know: usually "
    "a later version wrote the fragment.",
    did="Merged what holds the word as it merges any provenance: the word is "
    "kept as written, unless the merged document supersedes what held it (a "
    "reason for no concluded licence, or Pitloom's conclusion, once a fragment "
    "concludes one), which a line of its own says. No entry is written out for "
    "the elements of a run record whose default holds one.",
    effect="none",
    actor="none",
    advice="Nothing to do when a later Pitloom wrote the fragment. In a "
    "fragment written by hand, a word the line names may be misspelt.",
    subject_key="ELEMENT",
    since="0.26.0",
)

ENTRIES: Final = (
    FRAGMENT_INVALID_PROVENANCE,
    FRAGMENT_INVALID_CLAIM,
    FRAGMENT_UNSUPPORTED_SETTING,
    FRAGMENT_UNSUPPORTED_DEFAULT,
    FRAGMENT_UNSUPPORTED_WORD,
)
