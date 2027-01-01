# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The check of an SBOM whose URL-typed fields hold a credential: the one
check every surface's SBOM passes (the exporter's last step, and
``embed-wheel --sbom`` on the file it embeds). It rewrites no value (the
exporter masks a ``code`` or ``model_key`` one before:
:func:`mask_graph_values`): in the ``warn`` mode (the default) it is
stated as written with a ``WARNING:``; in the ``refuse`` mode the SBOM is
refused unless the run accepts the value by its fingerprint.

Only the fields of :data:`URL_FIELDS`, every string of a JSON statement
Pitloom writes (an annotation whose ``schema`` is under
:data:`PITLOOM_SCHEMA_PREFIX`: its field provenance, the artifact metadata it
copies from a model, a conflict's candidates, an enrichment's changes)
and every segment of a provenance comment line are read for a credential in a
URL, each as a whole value; a name, a version, any other string and any other
statement (text of another tool) by the URLs in them; prose (a description, a
licence's text) for none: a README example must not block a build. An access
token on its own is looked for in every string, prose included.

Split into :mod:`._fields` (what is read), :mod:`._mask` (the masking;
:mod:`._conflicts` of a conflict record),
:mod:`._find` (the walk;
:mod:`._statements` of a JSON statement, :mod:`._places` where a value
stands) and :mod:`._check` (the check); this package
re-exports their public names.

See also: :mod:`pitloom.export.spdx3_json` (the exporter),
:func:`pitloom.core.url_masking.find_url_credentials` (the detector),
:class:`pitloom.core.credential_policy.CredentialPolicy` (what a run
accepts) and :mod:`pitloom.messages.url_credentials` (the lines said).
"""

from __future__ import annotations

from pitloom.export._spdx3_credentials._check import check_graph_credentials
from pitloom.export._spdx3_credentials._conflicts import Limits, masked_record_value
from pitloom.export._spdx3_credentials._fields import (
    NOT_READ,
    PITLOOM_SCHEMA_PREFIX,
    REFERENCE_FIELDS,
    URL_FIELDS,
)
from pitloom.export._spdx3_credentials._find import (
    GraphFinding,
    find_graph_credentials,
)
from pitloom.export._spdx3_credentials._mask import (
    Stated,
    mask_graph_values,
    mask_object_values,
)

__all__ = [
    "NOT_READ",
    "PITLOOM_SCHEMA_PREFIX",
    "REFERENCE_FIELDS",
    "URL_FIELDS",
    "GraphFinding",
    "Limits",
    "Stated",
    "check_graph_credentials",
    "find_graph_credentials",
    "mask_graph_values",
    "mask_object_values",
    "masked_record_value",
]
