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


def _grader(expected: str) -> dict[str, Any]:
    """The one grader of a case that expects this skill, or none."""
    grader = {"name": f"starts-{expected}", "type": "tool_used", "tool": "Skill"}
    start = r'"skill"\s*:\s*"(?:[\w-]+:)?'
    if expected == _NO_SKILL:
        return {
            **grader,
            "input_match": f"{start}sbom-",
            "min": 0,
            "max": 0,
            "arm": "both",
        }
    return {**grader, "input_match": f'{start}{expected}"'}


@pytest.mark.parametrize("path", _CASES, ids=lambda path: path.parent.name)
def test_a_case_expects_one_skill_or_none(path: Path) -> None:
    """The grader passes on the skill its name states, and on no other."""
    case = _case(path)
    expected = _expected(path)
    assert case["name"] == path.parent.name
    assert case["execution"]["prompt"].strip()
    assert "Skill" in case["execution"]["allowed_tools"]
    assert expected in {*_SKILLS, _NO_SKILL}
    assert case["graders"] == [_grader(expected)]


@pytest.mark.parametrize("prefix", ["", "pitloom:"])
def test_a_grader_reads_the_skill_name_only(prefix: str) -> None:
    """With or without the plugin name, and never from the arguments."""
    for expected in (*_SKILLS, _NO_SKILL):
        pattern = _grader(expected)["input_match"]
        started = [
            s for s in _SKILLS if re.search(pattern, f'{{"skill":"{prefix}{s}"}}')
        ]
        assert started == (_SKILLS if expected == _NO_SKILL else [expected])
        assert not re.search(pattern, f'{{"skill":"other","args":"{expected}"}}')


def test_every_case_folder_is_read_here() -> None:
    """The tool also runs a case stored under another name or deeper."""
    folders = {p for p in (REPO_ROOT / "evals").iterdir() if p.name != "results"}
    assert folders == {path.parent for path in _CASES}
    assert all(
        [p.name for p in folder.iterdir()] == ["case.yaml"] for folder in folders
    )


def test_every_skill_has_cases_and_some_requests_start_none() -> None:
    """A new skill needs requests of its own."""
    assert {_expected(path) for path in _CASES} == {*_SKILLS, _NO_SKILL}
