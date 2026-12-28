# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a scan did not see of a package: its outcomes and id input.

See also: tests/test_unreadable_file_surfaces.py (each surface) and
tests/core/models_wheel/test_models_wheel_outside_clone.py (a clone).
"""

from __future__ import annotations

from itertools import combinations

from pitloom.core.unseen_payload import (
    OUTSIDE_LABEL,
    UnseenPayload,
    collected_payload,
    collecting,
)


def test_nothing_unseen_has_no_outcome_and_no_seed() -> None:
    unseen = UnseenPayload()
    assert (bool(unseen), unseen.outcomes(), unseen.seed()) == (False, (), None)


def test_each_kind_has_its_outcome_in_order_and_a_seed_of_its_own() -> None:
    unseen = UnseenPayload(files={"b", "a"}, directories={"d"}, outside=True)
    assert [(o.source.label, o.outcome, o.reason) for o in unseen.outcomes()] == [
        ("a", "failed", "file-unreadable"),
        ("b", "failed", "file-unreadable"),
        ("d", "failed", "dir-unlistable"),
        (OUTSIDE_LABEL, "refused", "outside-project"),
    ]
    others = [
        unseen,
        UnseenPayload(files={"a", "b", "d"}),
        UnseenPayload(files={"a", "b"}, directories={"d"}),
        UnseenPayload(directories={"a", "b", "d"}),
        UnseenPayload(outside=True),
    ]
    assert all(others)
    assert all(a.seed() != b.seed() for a, b in combinations(others, 2))


def test_the_record_is_the_blocks_only() -> None:
    outer = UnseenPayload()
    assert collected_payload() is None
    with collecting(outer):
        with collecting(None):
            assert collected_payload() is None
        assert collected_payload() is outer
    assert collected_payload() is None
