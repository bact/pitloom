# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the Hugging Face Hub states of a model itself (``model_info``): its
owner, its parameter count and the revision it served.

See also: :mod:`pitloom.extract.remote.huggingface_field` (the other field
helpers of a Hub model) and
:mod:`pitloom.extract.remote.huggingface` (public facade).
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.legacy_entry import record_claim
from pitloom.core.model_originators import (
    ORIGINATORS_PROVENANCE_KEY,
    SUPPLIER_PROVENANCE_KEY,
    originator_names,
)
from pitloom.core.model_parameters import (
    PARAMETER_COUNT_PROVENANCE_KEY,
    ParameterCountRejected,
    stated_parameter_count,
)
from pitloom.core.purl import commit_hash
from pitloom.extract.ai_model.parameter_count import warn_parameter_count
from pitloom.extract.remote._hub_claims import api_claim, hub_entry, owner_entry

_log = logging.getLogger(__name__)


def _stated_count_claim(field: str) -> cm.Claim:
    """The parameter count the Hub states in ``model_info`` *field*: the
    Hub's own sum (another party's), detected there."""
    return cm.Claim(
        field=PARAMETER_COUNT_PROVENANCE_KEY,
        source=cm.SourceRef(
            label="Hugging Face Hub",
            kind=cm.KIND_REGISTRY,
            location=f"model_info {field}",
        ),
        asserter=cm.OTHER_PARTY,
        basis=cm.DETECTED,
    )


class HubProducer(NamedTuple):
    """A model's producer and parameter count as the Hub states them."""

    originators: list[str]  # the repository owner, or none
    supplier: str | None  # the same owner: the Hub distributes the model
    parameter_count: int | None


def hub_producer_and_count(
    hub_info: Mapping[str, Any], provenance: dict[str, str], where: str
) -> HubProducer:
    """The model's originator, supplier and parameter count as the Hub
    states them.

    The repository owner (``author``), one name, is both the originator and
    the supplier: the repository is where the model is distributed from.
    The count is ``safetensors.total``, else ``gguf.total``, recorded as
    stated: a rejected value (not a non-negative integer, or over the cap)
    leaves no count and logs one ``WARNING:`` naming *where*; ``0`` or
    absent leaves none, silently. Its ``Method`` is the one of a count summed
    from a file (the Hub sums the tensors too), so ``minimal`` provenance
    keeps it. *provenance* is set for each value recorded.
    """
    originators = originator_names(hub_info.get("author"))
    supplier = originators[0] if originators else None
    if originators:
        for field in (ORIGINATORS_PROVENANCE_KEY, SUPPLIER_PROVENANCE_KEY):
            provenance[field] = owner_entry(field, "model_info author")
    key, field = (
        ("safetensors_total", "safetensors.total")
        if "safetensors_total" in hub_info
        else ("gguf_total", "gguf.total")
    )
    try:
        count = stated_parameter_count(hub_info.get(key))
    except ParameterCountRejected as exc:
        warn_parameter_count(_log, exc, where, "huggingface")
        return HubProducer(originators, supplier, None)
    if count is not None:
        record_claim(provenance, _stated_count_claim(field))
    return HubProducer(originators, supplier, count)


class HubRevision(NamedTuple):
    """What the Hub states of the model revision it served."""

    version: str | None  # the commit hash, when it is one
    release_time: str | None  # the revision's commit time, ISO 8601 as stated


def hub_revision(hub_info: dict[str, Any], provenance: dict[str, str]) -> HubRevision:
    """Read the revision's commit hash and time from *hub_info*, recording
    their provenance (the commit is the head of the default branch: no
    revision is asked for). Either is ``None``, silently, when the Hub gave none (the
    time is parsed where it is written, with the other SBOM times)."""
    version = commit_hash(hub_info.get("sha"))
    if version:
        provenance["version"] = hub_entry(
            api_claim("version", "#/sha", cm.ORIGINATOR, rule=cm.RULE_DEFAULT_BRANCH),
            "model_info sha",
        )
    stated = hub_info.get("last_modified")
    release_time = (
        stated.strip() if isinstance(stated, str) and stated.strip() else None
    )
    if release_time:
        provenance["release_time"] = hub_entry(
            api_claim("release_time", "#/lastModified", cm.OTHER_PARTY),
            "model_info last_modified",
        )
    return HubRevision(version, release_time)
