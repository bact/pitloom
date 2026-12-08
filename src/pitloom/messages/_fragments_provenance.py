# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment's provenance records the merge does not take as they are
(``fragment-invalid/provenance``): a run record that breaks its own rules
(not adopted), one whose scope names elements outside its fragment (they
get no default from it), and a ``fields`` statement holding a key its
schema has not (not read).

See also: :mod:`pitloom.messages._fragments_say` (its helpers),
:mod:`pitloom.assemble.spdx3._run_record_merge` (the caller)
and :mod:`pitloom.messages._fragments_merge` (the other merge lines).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._fragments import MERGE_PREFIX
from pitloom.messages._types import ASK_FIRST, Line, Message

_ELEMENT: Final = f"{MERGE_PREFIX}ELEMENT=%(spdx_id)s: "

#: A run record that breaks its rules: not adopted.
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
#: A ``fields`` statement with a key its schema has not.
STATEMENT_KEY_UNKNOWN_LINE: Final = Line(
    level="WARNING",
    template=f"{_ELEMENT}provenance statement holds a key its schema has not; not read",
    since="0.26.0",
)

FRAGMENT_INVALID_PROVENANCE: Final = Message(
    code="fragment-invalid/provenance",
    condition="invalid",
    lines=(
        RUN_RECORD_MALFORMED_LINE,
        RUN_RECORD_OUTSIDE_LINE,
        STATEMENT_KEY_UNKNOWN_LINE,
    ),
    summary="A provenance record of an SBOM fragment breaks the rules of "
    "its schema: a run record with an unknown key, a setting or default "
    "Pitloom does not write, or a scope naming elements of another "
    "fragment; or a fields statement with a key its schema has not.",
    did="Did not take the record as it is: a malformed run record is left "
    "out, so no default reaches the elements of its run; a scope reaches "
    "only its own fragment's elements; a statement with an unknown key is "
    "kept but not read.",
    effect="thinner",
    actor="user",
    advice="Tell the user which fragment's record is malformed, as the line "
    "says. They generate the fragment again with Pitloom rather than edit "
    "its provenance records by hand. Do not edit the fragment for them; "
    f"{ASK_FIRST}",
    subject_key="ELEMENT",
    since="0.26.0",
)

ENTRIES: Final = (FRAGMENT_INVALID_PROVENANCE,)
