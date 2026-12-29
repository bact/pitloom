# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a fragment merge joins two comments of one element: the parts the
first lacks, a provenance line's under that line's prefix.

See also: test_fragments_merge_lines.py (what a merge says),
tests/core/test_loom_dataset_claims.py (two runs of one function, merged).
"""

from __future__ import annotations

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_props import _joined, _merge_comment

_OLD, _NEW = "Metadata provenance: ", "Metadata provenance/1: "


@pytest.mark.parametrize(
    ("whole", "more", "want"),
    [
        (f"{_NEW}a: 1; b: 1", f"{_NEW}a: 1; b: 2; c: 1", f"\n{_NEW}b: 2; c: 1"),
        (f"{_NEW}b: 1", f"{_NEW}a: 1; b: 1; c: 1", f"\n{_NEW}a: 1; c: 1"),
        (f"{_NEW}a: 1; b: 1", f"{_NEW}b: 1", ""),
        (f"{_OLD}a: 1", f"{_NEW}a: 1", f"\n{_NEW}a: 1"),
        ("x; y", "y; z; w", "; z; w"),
        ("x", f"x\n{_NEW}a: 1\nz", f"\n{_NEW}a: 1\nz"),
        ("b", "a; b; c", "; a; c"),
    ],
    ids=[
        "first-held",
        "middle-held",
        "all-held-moved",
        "other-form",
        "plain",
        "lines",
        "plain-middle-held",
    ],
)
def test_the_parts_of_a_provenance_line_stay_under_its_prefix(
    whole: str, more: str, want: str
) -> None:
    assert _joined(whole, more) == whole + want


def test_a_comment_with_nothing_left_to_say_goes() -> None:
    """Two fragments whose derivation notes name no derivation."""
    edge = spdx3.Relationship(comment="derivation: ")
    _merge_comment(edge, edge.comment, "derivation: , ")
    assert edge.comment is None
