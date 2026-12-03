# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence rule ids: stable kebab-case, and the docs list each one, in
order: the rule table of the decision-rules page, and the brief table of
the provenance page, worded as :data:`LICENSE_RULES` words it.

See also: tests/assemble/test_license_detection_ties.py (which decision
takes which rule).
"""

from __future__ import annotations

import re
from pathlib import Path

from pitloom.extract._license_rules import LICENSE_RULES

_DOCS = Path(__file__).resolve().parents[2] / "docs"


def _section(page: str, heading: str) -> str:
    """The text of *page* under *heading*, up to the next heading."""
    text = (_DOCS / page).read_text(encoding="utf-8")
    return re.split(r"^#{1,3} ", text.split(heading, 1)[1], flags=re.M)[0]


def test_each_rule_id_is_kebab_case() -> None:
    assert all(re.fullmatch(r"[a-z]+(?:-[a-z]+)*", rule) for rule in LICENSE_RULES)


def test_the_decision_rules_page_defines_every_rule_in_order() -> None:
    section = _section("licence-decision-rules.md", "## The rules\n")
    listed = re.findall(r"^\| (\d+) \| `([a-z-]+)` \|", section, re.M)
    assert listed == [(str(n), rule) for n, rule in enumerate(LICENSE_RULES, 1)]


def test_the_provenance_page_lists_every_rule_in_brief_in_order() -> None:
    section = _section("metadata-provenance-licences.md", "### Licence rules\n")
    listed = re.findall(
        r"^\| \[`([a-z-]+)`\]\(licence-decision-rules\.md#the-rules\) \| (.+)\. \|$",
        section,
        re.M,
    )
    assert [(rule, brief.lower()) for rule, brief in listed] == [
        (rule, brief.lower()) for rule, brief in LICENSE_RULES.items()
    ]
