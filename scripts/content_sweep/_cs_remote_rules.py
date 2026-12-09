# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The classes of the remote-route sweep (``--remote``) and the rulings
they rest on, in one table (:data:`RULINGS`), with the tables each class
reads: where a base entry's source is found in the claim form
(:data:`SOURCES`), which entries a ruling dropped (:data:`DROPPED_FIELDS`),
what the run record gained (:data:`RUN_RECORD_KEYS`), the claim of a value
taken from the invocation (:data:`INVOCATION_CLAIM`) and the new refusals
(:data:`REFUSALS`).

``step 6`` is ``working-docs/design/provenance-taxonomy/wiring-step-6/``
(``questions.md``, ``pull-requests.md``); ``step 4`` and ``step 5`` are
its sibling folders.

See also: ``_cs_remote_classify.py`` (the compare),
``working-docs/implementation/remote-routes-sweep.md``.
"""

from __future__ import annotations

import json
import re
from typing import Any, NamedTuple

from _cs_project_rules import UNEXPLAINED, as_text, claim_of_text, transparent

__all__ = [
    "CLASSES",
    "RULINGS",
    "claims_of_text",
    "is_invocation",
    "is_refusal",
    "is_transparent",
    "same_source",
]

CLAIM_FORM = "claim-form"
DROPPED = "dropped-by-ruling"
OUTCOME = "source-outcome"
RUN_RECORD = "run-record"
SINGULAR = "key-singular"
INVOCATION = "invocation-claim"
REFUSAL = "refusal"
TABLE_PART = "table-part"
OMITTED = "transparent-omitted"
KEPT = "kept-at-minimal"
LOCATION = "download-location"
STATEMENT = "statement-added"
#: Each class -> the ruling or the plan row it rests on.
RULINGS = {
    CLAIM_FORM: "step 6 plan, PR 6.2 examples (a), (b), (d), (e) and (j): each "
    "entry of the Hub and of the PyPI address route in the claim form, its "
    "source kept",
    DROPPED: "step 4 Q8 point 2 (an entry for a value the SBOM does not hold "
    "is dropped), plan example (j); with step 6 Q6 C for the PyPI `project_url`",
    OUTCOME: "step 6 plan, PR 6.2 examples (g) and (i), with Q4 A "
    "(`address-refused`) and Q5 B (`over-hub-fetch-limit`)",
    RUN_RECORD: "step 6 Q5 B (`hub_fetch_limit`), plan example (g) "
    "(`hub_timeout`) and Q9 (`asked`)",
    SINGULAR: 'step 5 "Names are singular" (`extra_lists.hf.*` is `extra_list.hf.*`)',
    INVOCATION: 'owner ruling "D" of 2026-12-09, which supersedes step 6 Q1 B '
    "(a value taken from the invocation gets a claim)",
    REFUSAL: "step 6 Q9 as GitHub PR 715 builds it (`asked.target` holds at "
    "most 2,048 characters, so a longer PyPI address is refused); the refusal "
    "of an invisible or control character is on no ruling page",
    TABLE_PART: "step 6 plan, PR 6.2 example (c): one entry for each part of "
    "the `extra_data` table, today's entry for the table kept",
    OMITTED: "step 6 Q7 A (`card` and `repository` are transparent kinds) with "
    "step 4 R-2s (a comment line leaves a transparent claim out)",
    KEPT: "step 6 Q7 A (`minimal` keeps more than today: a registry's claim, "
    "and a card's or a file's that says how it was read)",
    LOCATION: "step 6 Q6 C, plan example (k) (on the PyPI address route the "
    "download location is the URL of the file fetched)",
    STATEMENT: "follows from the classes above: a fields statement the base "
    "did not write holds the entries they explain",
}
CLASSES = (UNEXPLAINED, *RULINGS)

HUB = "Hugging Face Hub"
HUB_API = "Hugging Face Hub API"
PYPI_API = "PyPI JSON API"
CARD = "README.md"


class Source(NamedTuple):
    """Where a base entry's source is found on the head: the base's
    source label and a pattern its location (``Field:``) matches whole;
    the head claim's kind, source label and JSON pointer (a ``{}`` takes
    the pattern's last group; ``""``: no pointer is checked)."""

    label: str
    location: str
    kind: str
    source: str
    pointer: str


#: Tried in order; the first whose label and location match decides.
SOURCES = (
    Source(HUB, r"model card YAML \((\w+)\)", "card", CARD, "#/{}"),
    Source(HUB, r"(?:model|dataset) card", "card", CARD, ""),
    Source(HUB, r"model_info tags \(.*\)", "registry", HUB_API, "#/tags"),
    Source(HUB, r"(?:model|dataset)_info author", "registry", HUB_API, "#/author"),
    Source(HUB, r"(?:model|dataset)_info sha", "registry", HUB_API, "#/sha"),
    Source(HUB, r"model_info last_modified", "registry", HUB_API, "#/lastModified"),
    Source(HUB, r"model_info safetensors\.total", "registry", HUB_API, "#/safetensors"),
    Source(HUB, r"model_info gguf\.total", "registry", HUB_API, "#/gguf"),
    Source(HUB, r"model_id", "registry", HUB_API, "#/id"),
    Source(HUB, r"config\.json \((\w+)\)", "repository", "config.json", "#/{}"),
    Source(HUB, r"generation\.(\w+)", "repository", "generation_config.json", "#/{}"),
    Source(HUB, r"(\w+)", "repository", "config.json", "#/{}"),
    Source("PyPI", r"", "registry", PYPI_API, "#/urls/"),
    Source(PYPI_API, r"", "registry", PYPI_API, "#/info/version"),
)
#: A base entry's key -> the key of its claim, where the two differ.
CLAIM_KEYS = {"release_version": "version"}
#: The entries a ruling dropped, by element type: the SBOM holds no value
#: of them (step 4 Q8 point 2; ``project_url``: with step 6 Q6 C).
DROPPED_FIELDS = {
    "software_Package": (
        "project_url",
        "sha256",
        "sha256_declared",
        "release_status",
        "wheel_tags",
        "compatible_wheels_skipped",
    ),
}
#: The run record's new keys, by its map.
RUN_RECORD_KEYS = {
    "run.setting": ("hub_fetch_limit", "hub_timeout"),
    "run.asked": ("target", "version"),
}
#: The claim of a value taken from the command line, every facet of it.
INVOCATION_CLAIM = {
    "source": "command line",
    "kind": "config",
    "location": "target",
    "asserter": "sbom-author",
    "basis": "declared",
}
#: The one field built with the invocation's claim.
INVOCATION_FIELD = "name"
#: The claim that says the Hub answered with the id asked for.
HUB_ID_FIELD = "extra_data.hf.model_id"
#: The table whose parts each get an entry, and the list table renamed.
TABLE = "extra_data"
TABLE_PARTS = "extra_data.hf."
LIST_TABLE = "extra_lists"
LIST_PARTS = "extra_list.hf."
#: The kinds a ``minimal`` SBOM and a comment line leave a plain read of out.
TRANSPARENT_KINDS = ("card", "repository")
#: The new refusals: what the head's ``ERROR:`` line holds.
REFUSALS = (
    re.compile(
        r"^ERROR: .*URL=.*: holds an invisible or control character; .*"
        r"\[pypi-url-invalid\]$"
    ),
    re.compile(
        r"^ERROR: .*URL=.*: longer than 2048 characters, .*\[pypi-url-invalid\]$"
    ),
)
#: The line each source outcome is written on in a comment.
OUTCOME_LINE = "Source outcome/1: "
_OUTCOME_FACETS = ("source", "kind", "outcome", "reason")
_OUTCOMES = ("failed", "refused")


def claims_of_text(text: str) -> list[dict[str, Any]]:
    """The claim records *text* holds: a statement's JSON record or list
    of them, else a claim string (``Source: x | Kind: y | ...``); a base
    entry's ``Field:`` is read as its ``location``."""
    try:
        loaded = json.loads(text)
    except ValueError:
        loaded = None
    if isinstance(loaded, dict):
        return [loaded]
    if isinstance(loaded, list):
        return [item for item in loaded if isinstance(item, dict)]
    claim = claim_of_text(text)
    if "field" in claim:
        claim.setdefault("location", claim["field"])
    return [claim]


def same_source(base: dict[str, Any], head: dict[str, Any]) -> bool:
    """Whether the claim *head* names the source the base entry *base*
    names: the first row of :data:`SOURCES` that takes the base entry
    gives the head's kind, label and pointer (stated in the claim's
    location). Asserter, basis and the facets that say how a value was
    got are not looked at."""
    for source in SOURCES:
        found = re.fullmatch(source.location, as_text(base.get("location", "")))
        if base.get("source") == source.label and found is not None:
            pointer = source.pointer.format(*found.groups()[-1:])
            return (
                head.get("kind") == source.kind
                and head.get("source") == source.source
                and pointer in as_text(head.get("location", ""))
            )
    return False


def is_invocation(claim: dict[str, Any]) -> bool:
    """Whether *claim* is :data:`INVOCATION_CLAIM`, with no other facet."""
    return claim == INVOCATION_CLAIM


def is_transparent(claim: dict[str, Any]) -> bool:
    """Whether *claim* is a plain read of a card or a repository file."""
    return transparent(claim, TRANSPARENT_KINDS)


def is_refusal(line: str) -> bool:
    """Whether the stderr *line* is one of the new refusals."""
    return any(pattern.search(line) for pattern in REFUSALS)


def is_outcome(text: str) -> bool:
    """Whether *text* (a statement's item or a comment line) is a source
    outcome: a source and its kind, ``failed`` or ``refused``, a reason."""
    claim = claims_of_text(text.removeprefix(OUTCOME_LINE))[0]
    return (
        all(facet in claim for facet in _OUTCOME_FACETS)
        and claim["outcome"] in _OUTCOMES
    )
