# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The message for a reference of a merged document to an element of the
wrong type (``reference-type-invalid``), such as a ``suppliedBy`` that names
a package.

See also: :mod:`pitloom.assemble.spdx3._fragments_reference_types` (the
check) and :mod:`pitloom.messages._fragments` (``reference-not-found``).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._fragments import MERGE_PREFIX
from pitloom.messages._types import ASK_FIRST, Line, Message

#: One reference to an element of the wrong type.
REFERENCE_TYPE_LINE: Final = Line(
    level="WARNING",
    template=f"{MERGE_PREFIX}ELEMENT=%(spdx_id)s: %(property)s names "
    "%(reference)s, which is of the type %(actual_type)s, not "
    "%(reference_type)s; correct the fragment",
)
#: The merge that has one or more of them.
REFERENCE_TYPES_LINE: Final = Line(
    level="ERROR",
    template="%(number)s reference(s) to elements of the wrong type in the "
    "merged document; correct the fragments",
)

REFERENCE_TYPE_INVALID: Final = Message(
    code="reference-type-invalid",
    condition="invalid",
    lines=(REFERENCE_TYPE_LINE, REFERENCE_TYPES_LINE),
    summary="After the fragments merged, a property that must name an object "
    "of one type names one of another: suppliedBy, originatedBy or createdBy "
    "something that is no agent, createdUsing no tool, verifiedUsing no "
    "integrity method, or any other property likewise. The object is in "
    "another fragment than the reference; within one fragment it is "
    "fragment-invalid.",
    did="Said each reference as a WARNING, then wrote nothing: no SBOM is "
    "written, the command exits 1, the build hook fails the build and the "
    "library raises pitloom.assemble.FragmentMergeError carrying the code.",
    effect="not-written",
    actor="user",
    advice="Tell the user which property of which element names what, as the "
    "WARNING lines say. They correct the fragment, or generate it again with "
    "the tool that wrote it. Do not edit a fragment you did not draft in this "
    f"session; {ASK_FIRST} The same merge run again fails the same way.",
    subject_key="ELEMENT",
    since="0.26.0",
)

ENTRIES: Final = (REFERENCE_TYPE_INVALID,)
