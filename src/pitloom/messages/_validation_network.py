# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An SBOM that was not checked, as ``spdx3-validate`` could not download the
SPDX 3 files it checks with (``validation-network-failed``), or something else
came in place of one (``validation-network-failed/replaced``).

See also: :mod:`pitloom.messages._sbom_input` (``sbom-invalid``: a check that
ran), :mod:`pitloom.messages._sbom_validation_say` (which of the two is said).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._sbom_input import VALIDATOR_ABOVE
from pitloom.messages._types import Line, Message

#: What every line of ``validation-network-failed`` states as the cause.
_NOT_DOWNLOADED: Final = "not checked, a file the check needs was not downloaded"

#: A document ``spdx3-validate`` had no schema, shapes or context for.
VALIDATION_NOT_RUN_LINE: Final = Line(
    level="ERROR",
    template=f"FILE=%(file)s: {_NOT_DOWNLOADED}; {VALIDATOR_ABOVE}",
)
#: The same, for several documents.
VALIDATIONS_NOT_RUN_LINE: Final = Line(
    level="ERROR",
    template=f"the SBOMs were {_NOT_DOWNLOADED}; {VALIDATOR_ABOVE}",
)
#: The same, for the SBOM of ``embed-wheel --sbom --validate``.
GIVEN_SBOM_NOT_RUN_LINE: Final = Line(
    level="ERROR",
    template=f"FILE=%(file)s: {_NOT_DOWNLOADED}; no wheel was written",
)

VALIDATION_NETWORK_FAILED: Final = Message(
    code="validation-network-failed",
    condition="network-failed",
    lines=(
        VALIDATION_NOT_RUN_LINE,
        VALIDATIONS_NOT_RUN_LINE,
        GIVEN_SBOM_NOT_RUN_LINE,
    ),
    summary="An SBOM was not checked: spdx3-validate downloads the SPDX 3 "
    "context, schema and shapes on every run, from spdx.org, which redirects "
    "to spdx.github.io, and one of them did not arrive (no network, a proxy "
    "that refuses, a server error), or the SBOM names a further @context that "
    "did not. Says nothing about the rest of the SBOM, which may be valid; "
    "one that fails the check is "
    "sbom-invalid. The validator's text comes before, each line after "
    "spdx3-validate: .",
    did="Did not check the SBOM. 'loom fragment validate' and 'loom "
    "validate-wheel' exit 1; 'embed-wheel --validate' exits 1 too, with no "
    "wheel written for an SBOM given (--sbom), and the wheel already written "
    "for one it generated.",
    effect="not-written",
    actor="user",
    advice="Tell the user that the SBOM was not checked, never that it is "
    "invalid, and what the validator reported. They run again with access to "
    "spdx.org and spdx.github.io. Do not edit the SBOM, and do not drop "
    "--validate to get past it.",
    subject_key="FILE",
    since="0.26.0",
)

#: What every line of ``validation-network-failed/replaced`` states.
_REPLACED: Final = "not checked, what spdx.org returned is not the SPDX 3 file needed"
_WHO: Final = "a sign-in or proxy page may have answered"

#: A document ``spdx3-validate`` got another file for.
VALIDATION_REPLACED_LINE: Final = Line(
    level="ERROR", template=f"FILE=%(file)s: {_REPLACED}; {_WHO}"
)
#: The same, for several documents.
VALIDATIONS_REPLACED_LINE: Final = Line(
    level="ERROR", template=f"the SBOMs were {_REPLACED}; {_WHO}"
)
#: The same, for the SBOM of ``embed-wheel --sbom --validate``.
GIVEN_SBOM_REPLACED_LINE: Final = Line(
    level="ERROR", template=f"FILE=%(file)s: {_REPLACED}; no wheel was written"
)

VALIDATION_FILE_REPLACED: Final = Message(
    code="validation-network-failed/replaced",
    condition="network-failed",
    lines=(
        VALIDATION_REPLACED_LINE,
        VALIDATIONS_REPLACED_LINE,
        GIVEN_SBOM_REPLACED_LINE,
    ),
    summary="An SBOM was not checked: the context, schema or shapes that "
    "spdx3-validate downloaded from spdx.org did arrive, but as something "
    "else (a sign-in page of the network, a page of a proxy, an empty or cut "
    "file). Says nothing about the SBOM, valid or not.",
    did=VALIDATION_NETWORK_FAILED.did,
    effect="not-written",
    actor="user",
    advice="Tell the user that the SBOM was not checked, never that it is "
    "valid or invalid. They sign in to the network, or have the proxy let "
    "spdx.org and spdx.github.io through, and run again. Do not edit the "
    "SBOM, and do not drop --validate to get past it.",
    subject_key="FILE",
    since="0.26.0",
)

ENTRIES: Final = (VALIDATION_NETWORK_FAILED, VALIDATION_FILE_REPLACED)
