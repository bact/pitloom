# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The differences the rules were written from: for each kind, how many, in how
many runs, and a digest of them all (``seen.jsonl``).

A rule names a kind by a pattern, so it would name a later loss of the same
kind too. The digest tells that: a kind whose differences are not those read is
told, with a rule or without. The runs on the environment the sweep runs in
(``p-env``) are left out, for they differ from machine to machine.

See also: ``_rs_rules.py`` (the rules), ``_rs_diff.py`` (what a kind is).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from _rs_diff import Difference

__all__ = ["changed", "write_seen"]

_ENVIRONMENT = "p-env/"
Seen = dict[str, tuple[int, int, str]]


def _seen(kinds: dict[str, list[Difference]]) -> Seen:
    held = {}
    for kind, found in kinds.items():
        ones = [one for one in found if not one.run.startswith(_ENVIRONMENT)]
        said = sorted(
            json.dumps([one.run, one.subject, one.base, one.head]) for one in ones
        )
        digest = hashlib.sha256("\n".join(said).encode()).hexdigest()[:16]
        if ones:
            held[kind] = (len(ones), len({one.run for one in ones}), digest)
    return held


def write_seen(path: Path, kinds: dict[str, list[Difference]]) -> None:
    """Write *kinds* to *path* as read."""
    lines = [json.dumps([kind, *said]) for kind, said in sorted(_seen(kinds).items())]
    path.write_bytes("".join(f"{line}\n" for line in lines).encode())


def changed(path: Path, kinds: dict[str, list[Difference]]) -> list[str]:
    """Each kind whose differences are not those of *path*, with both counts;
    every kind where there is no such file.

    Raises:
        ValueError: a line of the file is not one :func:`write_seen` writes.
    """
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    old: Seen = {}
    for line in text.splitlines():
        kind, *said = json.loads(line)
        count, runs, digest = said
        old[kind] = (count, runs, digest)
    new = _seen(kinds)
    none = (0, 0, "")
    told = []
    for kind in sorted(old.keys() | new.keys()):
        was, now = old.get(kind, none), new.get(kind, none)
        if was != now:
            counts = f"{was[0]} in {was[1]} runs, now {now[0]} in {now[1]}"
            told.append(f"KIND={kind}: not the differences read: {counts}")
    return told
