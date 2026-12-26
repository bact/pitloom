# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The marker texts of the Model Provenance Kit's families
(``--provenance-scan``), for the drift guard on quotes.

See also: tests/messages/_quote_markers.py and
tests/messages/_quote_markers_git.py (the tables these join, here).
"""

from __future__ import annotations

from tests.messages._quote_markers import MARKERS
from tests.messages._quote_markers_config import CONFIG_MARKERS
from tests.messages._quote_markers_git import GIT_MARKERS

#: As :data:`tests.messages._quote_markers.MARKERS`, for the kit's families.
KIT_MARKERS: dict[str, tuple[str, ...]] = {
    "base-model-ambiguous": (
        "cannot tell from the report whether",
        "names by no Hugging Face model id",
    ),
    "base-model-conflict": (
        "none of its declared base models",
        "does not share weights with declared base model",
    ),
    "model-config-conflict": ("states config values its weights contradict",),
    "provenance-kit-missing": ("provenancekit is not on PATH",),
    "provenance-kit-unsupported": (
        "is not a version Pitloom was tested with",
        "; support unconfirmed",
    ),
    "provenance-report-malformed": (
        "output could not be parsed as JSON",
        "output holds no JSON object at its top level",
        "not a provenancekit compare or scan report",
    ),
    "provenance-scan-no-effect": (
        "not scanned with provenancekit",
        "by provenancekit: ",
        "compare from the local Hugging Face cache makes no network request",
    ),
    "provenance-scan-unsafe": ("after it exited, and may still be running",),
    "provenance-scan-unusable": (
        "computed no weight signals",
        "the time allowed; no report read",
        "; no report read",
        "wrote no report; nothing read",
        "not run as the provenance kit",
        "could not be started as the provenance kit",
    ),
}

#: Every family's markers: what the guards read.
ALL_MARKERS: dict[str, tuple[str, ...]] = {
    **MARKERS,
    **CONFIG_MARKERS,
    **GIT_MARKERS,
    **KIT_MARKERS,
}
