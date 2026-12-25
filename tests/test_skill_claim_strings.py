# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every claim string the ``sbom-enrich`` skill tells an agent to write is
one Pitloom's own parser reads.

See also: :mod:`tests.test_skill_frontmatter`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from pitloom.core.claim import claim_problems, claim_string, parse_claim_string

# Reads repository files, which a Windows checkout may hold with CRLF line ends.
pytestmark = pytest.mark.platform

REPO_ROOT = Path(__file__).resolve().parents[1]
_SKILL = REPO_ROOT / "skills" / "sbom-enrich"
#: Each file that shows lines an agent writes, with how many it shows.
_FILES = {
    _SKILL / "SKILL.md": 1,
    _SKILL / "references" / "provenance-roles.md": 6,
    _SKILL / "references" / "examples.md": 9,
    REPO_ROOT / "docs" / "agent-skills.md": 1,
}
#: A line of a text block, the ``comment`` of a JSON example, or a code span.
_SHOWN = (
    re.compile(r"^ *(Source: .*\| Asserter: .*)$", re.MULTILINE),
    re.compile(
        r'"comment": "(?:Metadata provenance/2: license: )?'
        r'(Source: (?:[^"\\]|\\.)*)"'
    ),
    re.compile(r"`(Source: [^`]*\|\s[^`]*Asserter: [^`]*)`"),
)


def _lines(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    lines = [m.group(1) for m in _SHOWN[0].finditer(text)]
    lines += [json.loads(f'"{m.group(1)}"') for m in _SHOWN[1].finditer(text)]
    lines += [m.group(1) for m in _SHOWN[2].finditer(text)]
    return lines


@pytest.mark.parametrize("path", _FILES, ids=lambda p: p.name)
def test_skill_claim_strings_read(path: Path) -> None:
    lines = _lines(path)
    assert len(lines) == _FILES[path]
    for line in lines:
        parsed = parse_claim_string(line, field="license")
        assert not parsed.problems, line
        assert not claim_problems(parsed.claim), line
        assert parsed.claim.asserter is not None, line
        # The keys are in the order Pitloom writes them.
        assert claim_string(parsed.claim) == line


@pytest.mark.parametrize(
    "path",
    [*sorted(_SKILL.glob("**/*.md")), REPO_ROOT / "docs" / "agent-skills.md"],
    ids=lambda p: p.name,
)
def test_skill_shows_no_old_marker(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert not re.search(r"Role: |Overrides: |sbomAuthorSupplied", text)


def test_skill_licence_relationships_are_never_an_agents() -> None:
    """No example links a licence on an agent's or another party's word."""
    text = (_SKILL / "references" / "examples.md").read_text(encoding="utf-8")
    comments = re.findall(
        r'"comment": "((?:[^"\\]|\\.)*)",\s+"from": "[^"]*",\s+'
        r'"relationshipType": "has(?:Concluded|Declared)License"',
        text,
    )
    assert comments, "guard would pass vacuously"
    assert not [c for c in comments if re.search("Asserter: (ai-agent|other)", c)]
