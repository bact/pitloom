# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The requests in ``evals/`` name skills that exist, and cover each one.

``claude plugin eval`` runs them by hand (it calls a paid model); nothing
here does. See working-docs/implementation/skills-trigger-coverage-sweeps.md.

See also: :mod:`tests.test_skill_frontmatter`.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

# Reads repository files, which a Windows checkout may hold with CRLF line ends.
pytestmark = pytest.mark.platform

REPO_ROOT = Path(__file__).resolve().parents[1]
_SKILLS = sorted(path.parent.name for path in REPO_ROOT.glob("skills/*/SKILL.md"))
_CASES = sorted(REPO_ROOT.glob("evals/*/case.yaml"))
_NO_SKILL = "no-sbom-skill"


def _case(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def _expected(path: Path) -> str:
    (grader,) = _case(path)["graders"]
    return str(grader["name"]).removeprefix("starts-")


@pytest.mark.parametrize("path", _CASES, ids=lambda path: path.parent.name)
def test_a_case_expects_one_skill_or_none(path: Path) -> None:
    """The grader passes on the skill its name states, and on no other."""
    case = _case(path)
    assert case["name"] == path.parent.name
    assert case["execution"]["prompt"].strip()
    (grader,) = case["graders"]
    expected = _expected(path)
    hits = [
        skill
        for skill in _SKILLS
        if re.search(grader["input_match"], f'{{"skill":"pitloom:{skill}"}}')
    ]
    if expected == _NO_SKILL:
        assert (hits, grader["min"], grader["max"]) == (_SKILLS, 0, 0)
    else:
        assert hits == [expected]
        assert "max" not in grader


def test_every_skill_has_cases_and_some_requests_start_none() -> None:
    """A new skill needs requests of its own."""
    assert {_expected(path) for path in _CASES} == {*_SKILLS, _NO_SKILL}
