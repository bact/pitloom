# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``license-record-invalid``: the conflict record of a package's licence
breaks a rule of a record, so it is not written.

See also: :mod:`pitloom.assemble.spdx3._license_record` (the check).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import Line, Message

LICENSE_RECORD_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: conflict record of the licence breaks its "
    "rules (%(broken_rules)s); not written",
)

LICENSE_RECORD_INVALID: Final = Message(
    code="license-record-invalid",
    condition="invalid",
    lines=(LICENSE_RECORD_LINE,),
    summary="The sources of a package state different licences, and the "
    "conflict record of them breaks a rule of a record: the claim a library "
    "caller gives as the provenance entry of a licence is of a party that may "
    "not state it (licence-slot-wrong), or has no Kind (kind-missing), say. No "
    "file Pitloom reads gives such a record.",
    did="Left the record out: the SBOM declares and concludes the licences as "
    "it does with one, and does not say that the sources disagree.",
    effect="thinner",
    actor="user",
    advice="Tell the user which package has a licence conflict the SBOM does "
    "not record, and the rules the line names. It gets its record when the "
    "claim the library caller gives is whole, or is left out: the caller is "
    "then named as the source. Do not change the licence for it.",
    subject_key="PACKAGE",
    since="0.26.0",
)

ENTRIES: Final = (LICENSE_RECORD_INVALID,)
