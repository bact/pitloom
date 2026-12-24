# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A credential in a value a conflict record holds is written masked (owner
ruling, 2026-12-24), wherever the SBOM states that value, an id apart:
:func:`mask_conflict_records`, over every ``conflict`` Annotation of the graph
as written, whoever built it (a metadata, licence, base-model or dependency
conflict, a merged fragment's), then :meth:`Records.copied` for each other
string.

It runs on the graph, after every comparison: two values that differ only in
the credential are still two values, and two candidates.

See also: :mod:`pitloom.export._spdx3_credentials._mask` (the walk of the
other strings) and :mod:`pitloom.export._spdx3_credentials._check` (the lines
said).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from pitloom.core.canonical_json import canonical_json, json_int
from pitloom.core.internal_error import reraise_internal
from pitloom.core.unkept_params import mask_unkept
from pitloom.core.untrusted_text import (
    escape_display_controls,
    unescape_display_controls_any,
)
from pitloom.core.url_masking import (
    find_url_credentials,
    holds_url_credentials,
    masked_given_path,
    sanitize_url,
)
from pitloom.export._spdx3_credentials._fields import (
    JSON_CONTENT_TYPE,
    PITLOOM_SCHEMA_PREFIX,
    STATEMENT_ID_KEYS,
)
from pitloom.export._spdx3_credentials._find import (
    GraphFinding,
    find_graph_credentials,
)

__all__ = ["Records", "mask_conflict_records"]

#: The keys of a conflict statement that hold no value: its ids and its form.
_KEPT_KEYS = STATEMENT_ID_KEYS | {"kind", "schema"}


def _secret_masked(text: str) -> str:
    """*text*, a string of a conflict record (a value or prose), with each
    credential in it masked; as it is when it holds none, or only what may
    be one (a weak finding: an ``ssh`` user name, a ``session``
    parameter)."""
    plain = unescape_display_controls_any(text)
    found = find_url_credentials(plain, account=True, embedded=True)
    if found and all(finding.weak for finding in found):
        return text
    # In prose, a URL ends at white space.
    masked = masked_given_path(plain, line=any(c.isspace() for c in plain))
    if masked == plain:
        if not holds_url_credentials(plain, account=True):
            return text
        # One URL whose user information holds white space.
        masked = sanitize_url(plain, weak=False)
        if masked == plain:
            return text
    masked = mask_unkept(masked)
    return masked if plain == text else escape_display_controls(masked)


@dataclass
class Records:
    """What the conflict records of one graph held a credential in."""

    #: Each string of a record masked, to its mask.
    masks: dict[str, str] = field(default_factory=dict)
    #: Each string this wrote.
    produced: set[str] = field(default_factory=set)
    #: The credentials of the graph before any was masked.
    before: list[GraphFinding] = field(default_factory=list)
    _any: re.Pattern[str] | None = None

    def copied(self, text: str) -> str:
        """*text*, not a string of a conflict record, with each value of one
        in it masked."""
        if not self.masks:
            return text
        if text in self.masks:
            masked = self.masks[text]
        else:
            if self._any is None:
                longest_first = sorted(self.masks, key=len, reverse=True)
                self._any = re.compile("|".join(map(re.escape, longest_first)))
            masked, found = self._any.subn(lambda m: self.masks[m[0]], text)
            if not found:
                return text
            masked = _secret_masked(masked)  # a credential that runs on
        self.produced.add(masked)
        return masked

    def cut(self, name: str) -> str:
        """*name*, the first words of a text cut with ``...``, masked when it
        is the start of a value of a conflict record."""
        start = name.removesuffix("...")
        if start == name:
            return name
        for raw, mask in self.masks.items():
            if raw.startswith(start):
                # The mask's start: the cut may fall before what shows that
                # a credential is one.
                masked = mask[: len(start)] + "..."
                self.produced.add(masked)
                return masked
        return name


def _masked_node(node: Any, key: str, records: dict[str, str]) -> Any:
    """*node*, at *key* of a conflict statement, each string masked and each
    one changed noted in *records*."""
    if isinstance(node, dict):
        return {k: _masked_node(v, k, records) for k, v in node.items()}
    if isinstance(node, list):
        return [_masked_node(item, key, records) for item in node]
    if not isinstance(node, str) or key in _KEPT_KEYS:
        return node
    masked = _secret_masked(node)
    if masked != node:
        records[node] = masked
    return masked


def _conflict_statement(element: dict[str, Any]) -> dict[str, Any] | None:
    """The data of *element*'s statement when it is a conflict record of a
    schema Pitloom writes, in any JSON form; else ``None``."""
    text = element.get("statement")
    if element.get("contentType") != JSON_CONTENT_TYPE or not isinstance(text, str):
        return None
    try:
        data = json.loads(text, parse_int=json_int)
    except ValueError as exc:
        reraise_internal(exc)
        return None
    if not isinstance(data, dict) or data.get("kind") != "conflict":
        return None
    schema = data.get("schema")
    if isinstance(schema, str) and schema.startswith(PITLOOM_SCHEMA_PREFIX):
        return data
    return None


def mask_conflict_records(graph: list[dict[str, Any]]) -> Records:
    """Mask, in place, each credential in a conflict record of *graph*; what
    was masked."""
    records = Records()
    changed: list[tuple[dict[str, Any], str]] = []
    for element in graph:
        try:
            data = _conflict_statement(element)
            if data is None:
                continue
            found: dict[str, str] = {}
            masked = _masked_node(data, "", found)
            if found:
                records.masks.update(found)
                changed.append((element, canonical_json(masked)))
        except RecursionError as exc:
            reraise_internal(exc)
    if changed:
        records.before = find_graph_credentials(graph)
        for element, statement in changed:
            element["statement"] = statement
        records.produced.update(records.masks.values())
    return records
