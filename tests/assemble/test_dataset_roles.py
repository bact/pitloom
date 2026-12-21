# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.assemble.spdx3.dataset_roles` called directly:
the edges of one dataset (:func:`role_relationships`), with no merge
dedupe to hide one, and their order across datasets (:func:`dataset_edges`).

See also: test_spdx3_dataset_relationships.py -- the same rule through a
whole document.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import subprocess
import sys

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.dataset_roles import (
    dataset_edges,
    is_blank_role,
    role_relationships,
)
from tests.build_and_read_shared import pitloom_subprocess_env

#: A child process: run on every OS.
pytestmark = pytest.mark.platform

_TRAINED = spdx3.RelationshipType.trainedOn
_TESTED = spdx3.RelationshipType.testedOn
_OTHER = spdx3.RelationshipType.other
_NO_TYPE = ": SPDX 3.0.1 has no such type"


@pytest.mark.parametrize(
    ("roles", "wanted"),
    [
        (["", "someNewRole"], [(_OTHER, f"someNewRole{_NO_TYPE}")]),
        ([""], [(_OTHER, "no role stated")]),
        ([None, 3, "trainedOn"], [(_TRAINED, None), (_OTHER, "no role stated")]),
    ],
    ids=["blank-beside-unknown", "blank-alone", "not-text"],
)
def test_a_role_naming_nothing_is_other_only_when_nothing_else_is(
    roles: list[object], wanted: list[tuple[str, str | None]]
) -> None:
    assert role_relationships(roles) == wanted


@pytest.mark.parametrize(
    ("role", "blank"),
    [("", True), (" \t\n", True), ("x", False), (" trainedOn ", False)],
    ids=["empty", "white-space", "text", "padded"],
)
def test_only_empty_or_white_space_text_is_a_blank_role(role: str, blank: bool) -> None:
    assert is_blank_role(role) is blank


#: More unknown roles than a hash seed is likely to iterate sorted.
_UNKNOWN = ("zeta", "eta", "alpha", "mu", "beta", "kappa")
_SCRIPT = (
    "import sys\n"
    "from pitloom.assemble.spdx3.dataset_roles import role_relationships\n"
    "roles = sys.argv[1:]\n"
    "print(list(set(roles)) == sorted(roles))\n"
    "print(role_relationships(roles)[0][1])\n"
)


def _unknown_comment(seed: str) -> tuple[bool, str]:
    """Whether a set of :data:`_UNKNOWN` iterates sorted under hash *seed*,
    and the comment of their ``other`` edge."""
    done = subprocess.run(
        [sys.executable, "-c", _SCRIPT, *_UNKNOWN],
        capture_output=True,
        check=True,
        env=pitloom_subprocess_env(PYTHONHASHSEED=seed),
        timeout=60,
    )
    set_sorted, comment = done.stdout.decode("utf-8").splitlines()
    return set_sorted == "True", comment


def test_unknown_roles_are_named_sorted_whatever_the_hash_seed() -> None:
    runs = [_unknown_comment(seed) for seed in ("1", "2")]
    assert not all(set_sorted for set_sorted, _ in runs)  # a set order differs
    assert {comment for _, comment in runs} == {
        "alpha, beta, eta, kappa, mu, zeta: SPDX 3.0.1 has no such types"
    }


def test_dataset_edges_put_trained_on_first_keeping_the_dataset_order() -> None:
    edges = dataset_edges(
        {
            "d1": ["testedOn"],
            "d2": ["validatedOn", "trainedOn"],
            "d3": ["finetunedOn", "someNewRole"],
        }
    )
    finetuned = f"finetunedOn{_NO_TYPE}; trainedOn is the nearest true one"
    validated = f"validatedOn{_NO_TYPE}; testedOn is the nearest true one"
    assert edges == [
        (_TRAINED, "d2", None),
        (_TRAINED, "d3", finetuned),
        (_TESTED, "d1", None),
        (_TESTED, "d2", validated),
        (_OTHER, "d3", f"someNewRole{_NO_TYPE}"),
    ]
