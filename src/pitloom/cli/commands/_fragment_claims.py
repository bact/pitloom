# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim strings ``loom fragment validate`` cannot read.

A claim string is a comment, or a part of one, that
:func:`~pitloom.core.claim.line.is_claim_line` takes as one: a line, or
what follows ``; `` where a merge joined two comments.

See also: :mod:`pitloom.cli.commands.fragment` (the command) and
:func:`pitloom.core.claim.parse_claim_string` (the reader).
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Final

from pitloom.core.claim import ClaimProblem, parse_claim_string
from pitloom.core.claim.class_problems import blocking, class_problems
from pitloom.core.claim.line import CLAIM_START, is_claim_line
from pitloom.core.internal_error import reraise_internal
from pitloom.messages import emit
from pitloom.messages.claims import CLAIM_INVALID_REASON_CLASS
from pitloom.messages.fragments import warn_claim_unread

__all__ = ["warn_unread_claims"]

log = logging.getLogger(__name__)

_PARTS: Final = re.compile(rf"\n|; (?={CLAIM_START})")


def _comments(document: Any) -> Iterator[tuple[str, str]]:
    """``(element id, comment)`` of each ``comment`` of *document*, in the
    document's order; the id is that of the object holding it, else of the
    nearest one above it, else ``-``."""
    stack: list[tuple[Any, str]] = [(document, "-")]
    while stack:
        node, held_by = stack.pop()
        if isinstance(node, list):
            stack += [(item, held_by) for item in reversed(node)]
        elif isinstance(node, dict):
            own = node.get("spdxId") or node.get("@id")
            element = own if isinstance(own, str) else held_by
            comment = node.get("comment")
            if isinstance(comment, str):
                yield element, comment
            stack += [(item, element) for item in reversed(list(node.values()))]


def _problems(document: Any) -> Iterator[tuple[str, tuple[ClaimProblem, ...]]]:
    """``(element id, problems)`` of each claim string of *document* that
    has any."""
    for element, comment in _comments(document):
        for part in _PARTS.split(comment):
            if not is_claim_line(part):
                continue
            text = part.lstrip().rstrip("\r")
            problems = parse_claim_string(text, field="").problems
            if problems:
                yield element, problems


def warn_unread_claims(path: Path) -> None:
    """One ``WARNING:`` when a comment of the JSON document at *path* holds
    a claim string that does not read, and one when a claim string holds a
    bad reason class, which costs only the class
    (:mod:`pitloom.core.claim.class_problems`). Nothing for a file that
    cannot be read or is not JSON: the validation says why."""
    try:
        document = json.loads(path.read_bytes())
    except (OSError, ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return
    unread: list[tuple[str, str]] = []
    rules: set[str] = set()
    for element, problems in _problems(document):
        rules.update(one.code for one in class_problems(problems))
        broken = blocking(problems)
        if broken:
            unread.append((element, f"{broken[0].code} at {broken[0].place}"))
    if unread:
        element, first = unread[0]
        warn_claim_unread(log, path, element, first, len(unread))
    if rules:
        emit(
            log,
            CLAIM_INVALID_REASON_CLASS,
            logging.WARNING,
            file=path,
            broken_rules=", ".join(sorted(rules)),
        )
