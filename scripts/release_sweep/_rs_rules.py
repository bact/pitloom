# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What was read of each kind of difference between 0.25.2 and 0.26.0: the
change it is part of, the pull requests that made it and the words of the
change log that tell it.

A kind belongs to the first rule one of whose patterns
(:func:`fnmatch.fnmatchcase`) matches it, in a run
one of its *runs* matches; an entry of a comment line is
matched as the same entry of a statement (``provenance``) too. A kind of no rule
is listed by the tool, so a change after this was read shows up. ``--trace``
gives the pull request to start reading from. For the next release
empty the table, and the tables of renamed names in ``_rs_read.py``.

See also: ``_rs_rules_surface.py`` and ``_rs_rules_content.py`` (the table),
``_rs_diff.py`` (what a kind is), ``_rs_report.py``.
"""

from __future__ import annotations

from fnmatch import fnmatchcase

from _rs_rule import Rule
from _rs_rules_content import CONTENT
from _rs_rules_surface import SURFACE

__all__ = ["RULES", "rule_of"]

RULES: tuple[Rule, ...] = SURFACE + CONTENT


def rule_of(kind: str, run: str) -> Rule | None:
    """The rule the difference *kind* of *run* belongs to, or ``None``."""
    names = {kind, kind.replace("comment-line ", "provenance ", 1)}
    for rule in RULES:
        if any(fnmatchcase(n, pattern) for n in names for pattern in rule.patterns):
            if any(fnmatchcase(run, where) for where in rule.runs):
                return rule
    return None
