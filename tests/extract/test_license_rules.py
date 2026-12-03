# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence rule ids: stable kebab-case, and the docs list each one, in
order.

See also: tests/assemble/test_license_detection_ties.py (which decision
takes which rule).
"""

from __future__ import annotations

import re
from pathlib import Path

from pitloom.extract._license_rules import LICENSE_RULES

_DOC = Path(__file__).resolve().parents[2] / "docs" / "metadata-provenance-licences.md"


def test_each_rule_id_is_kebab_case() -> None:
    assert all(re.fullmatch(r"[a-z]+(?:-[a-z]+)*", rule) for rule in LICENSE_RULES)


def test_the_docs_list_every_rule_in_order() -> None:
    section = _DOC.read_text(encoding="utf-8").split("### Licence rules", 1)[1]
    listed = re.findall(r"^\| `([a-z-]+)` \|", section.split("\n## ", 1)[0], re.M)
    assert listed == list(LICENSE_RULES)
