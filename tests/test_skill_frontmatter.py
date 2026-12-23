# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Portability guard: every ``skills/*/SKILL.md`` stays a valid Agent Skill.

The skills have no test suite of their own (see AGENTS.md's "Usage
surfaces"), and a client that validates strictly (claude.ai and the
Skills API upload, ``skills-ref validate``) rejects a frontmatter key
outside the specification -- Claude Code alone tolerates it. If a case
here fails, fix the ``SKILL.md`` (do not widen the allowlist unless the
Agent Skills specification itself grew).

See also: :mod:`tests.test_build_timeout_examples` (drift guard for the
duration examples in the same files).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_FILES = sorted(REPO_ROOT.glob("skills/*/SKILL.md"))
SKILL_DIRS = [path.parent for path in SKILL_FILES]

# Keys the Agent Skills specification allows in the frontmatter.
_ALLOWED_KEYS = frozenset(
    {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
)
_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_MAX_NAME = 64
_MAX_DESCRIPTION = 1024
_MAX_COMPATIBILITY = 500
# The specification: keep the SKILL.md body under 500 lines and about 5,000
# tokens (~20 KB). Ours is tighter, 400 lines and 16 KB; never raise it,
# move detail to references/ instead.
_MAX_BODY_LINES = 400
_MAX_BODY_BYTES = 16 * 1024
# A body pointer to a reference says when to read it, in the same sentence.
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z*`(\-])|\n\s*\n")
_CONDITION_RE = re.compile(
    r"\b(if|when|whenever|before|after|once|read)\b", re.IGNORECASE
)

_FENCE_RE = re.compile(r"^(```|~~~).*?^\1[ \t]*$", re.DOTALL | re.MULTILINE)
_SPAN_RE = re.compile(r"`[^`\n]*`")
# A code span that is exactly one skill markdown file name (a nested
# references/ path matches too, so the one-level check sees it).
_MENTION_RE = re.compile(r"^(?:\.\./)?(?:references/(?:[\w-]+/)*)?[\w-]+\.md$")
_LINK_RE = re.compile(r"\[[^\]\n]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_EXTERNAL_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#)", re.IGNORECASE)

# Files a skill names that belong to the user's project, not to the skill.
_PROJECT_FILES = frozenset({"README.md", "CONTRIBUTING.md"})
# Deliberate sibling-skill mentions: (skill, mention) -> skill that ships it.
_SIBLING_MENTIONS = {("sbom-enrich", "references/id-registry.md"): "sbom-generate"}


def _frontmatter(path: Path) -> dict[str, Any]:
    """Parse the YAML frontmatter block that must start at line 1."""
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines and lines[0] == "---", f"{path}: frontmatter must start at line 1"
    end = next((i for i, line in enumerate(lines[1:], 1) if line == "---"), None)
    assert end is not None, f"{path}: frontmatter is not closed"
    data = yaml.safe_load("\n".join(lines[1:end]))
    assert isinstance(data, dict), f"{path}: frontmatter is not a mapping"
    return data


def _relative_links(path: Path) -> list[str]:
    """Relative markdown link targets in *path*, outside code."""
    text = _SPAN_RE.sub("", _FENCE_RE.sub("", path.read_text(encoding="utf-8")))
    targets = (m.group(1).split("#", 1)[0] for m in _LINK_RE.finditer(text))
    return [t for t in targets if t and not _EXTERNAL_RE.match(t)]


def _mentions(path: Path) -> list[str]:
    """Skill markdown file names written as a whole code span in *path*."""
    text = _FENCE_RE.sub("", path.read_text(encoding="utf-8"))
    spans = (m.group(0).strip("`") for m in _SPAN_RE.finditer(text))
    return [s for s in spans if _MENTION_RE.match(s) and s not in _PROJECT_FILES]


def _mention_exists(skill_dir: Path, md_file: Path, mention: str) -> bool:
    """A mention resolves beside its file, or from the skill directory."""
    sibling = _SIBLING_MENTIONS.get((skill_dir.name, mention))
    if sibling is not None:
        return (skill_dir.parent / sibling / mention).is_file()
    return any(
        (base / mention).resolve().is_file() for base in (md_file.parent, skill_dir)
    )


def _body(path: Path) -> str:
    """The SKILL.md text after the closing frontmatter delimiter."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    end = next(i for i, line in enumerate(lines[1:], 1) if line.rstrip() == "---")
    return "".join(lines[end + 1 :])


def _skill_markdown(skill_dir: Path) -> list[Path]:
    return [skill_dir / "SKILL.md", *sorted(skill_dir.glob("references/*.md"))]


def test_skills_found() -> None:
    """Guard against a vacuous pass: the glob must find the shipped skills."""
    assert [d.name for d in SKILL_DIRS] == [
        "sbom-enrich",
        "sbom-generate",
        "sbom-validate",
    ]


@pytest.mark.parametrize("skill_dir", SKILL_DIRS, ids=lambda d: d.name)
class TestSkillFrontmatter:
    """Frontmatter rules from the Agent Skills specification."""

    def test_keys_are_specified(self, skill_dir: Path) -> None:
        extra = set(_frontmatter(skill_dir / "SKILL.md")) - _ALLOWED_KEYS
        assert not extra, f"keys outside the specification: {sorted(extra)}"

    def test_name(self, skill_dir: Path) -> None:
        name = _frontmatter(skill_dir / "SKILL.md")["name"]
        assert isinstance(name, str)
        assert _NAME_RE.match(name)
        assert len(name) <= _MAX_NAME
        assert name == skill_dir.name
        assert "anthropic" not in name
        assert "claude" not in name

    def test_description(self, skill_dir: Path) -> None:
        description = _frontmatter(skill_dir / "SKILL.md")["description"]
        assert isinstance(description, str)
        assert description.strip()
        assert len(description) <= _MAX_DESCRIPTION
        assert "<" not in description
        assert ">" not in description

    def test_compatibility(self, skill_dir: Path) -> None:
        data = _frontmatter(skill_dir / "SKILL.md")
        assert "compatibility" in data, "declare what the skill needs to run"
        compatibility = data["compatibility"]
        assert isinstance(compatibility, str)
        assert compatibility.strip()
        assert len(compatibility) <= _MAX_COMPATIBILITY

    def test_body_size(self, skill_dir: Path) -> None:
        body = _body(skill_dir / "SKILL.md")
        assert len(body.splitlines()) <= _MAX_BODY_LINES, "move detail to references/"
        assert len(body.encode("utf-8")) <= _MAX_BODY_BYTES, (
            "move detail to references/"
        )


def _orphaned_references(skill_dir: Path) -> list[str]:
    """The ``references/*.md`` files of *skill_dir* that ``SKILL.md`` does not
    name, where a ``messages-<topic>.md`` page counts as named when ``SKILL.md``
    names ``references/messages.md`` and that index links the page (a topic
    page by its anchor, a values page by its file)."""
    body = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    index = skill_dir / "references" / "messages.md"
    index_text = index.read_text(encoding="utf-8") if index.is_file() else ""
    orphans: list[str] = []
    for ref in sorted((skill_dir / "references").glob("*.md")):
        if ref.name.startswith("messages-"):
            named = "references/messages.md" in body and any(
                f"]({ref.name}{end}" in index_text for end in ("#", ")")
            )
        else:
            named = f"references/{ref.name}" in body
        if not named:
            orphans.append(ref.name)
    return orphans


@pytest.mark.parametrize("skill_dir", SKILL_DIRS, ids=lambda d: d.name)
class TestSkillReferences:
    """Files a skill ships stay reachable and one level deep."""

    def test_relative_links_resolve(self, skill_dir: Path) -> None:
        for md_file in _skill_markdown(skill_dir):
            for target in _relative_links(md_file):
                resolved = (md_file.parent / target).resolve()
                assert resolved.exists(), f"{md_file}: broken link {target}"

    def test_named_files_resolve(self, skill_dir: Path) -> None:
        """Every skill file named in a code span exists (none named: vacuous)."""
        assert _mentions(skill_dir / "SKILL.md"), "guard would pass vacuously"
        for md_file in _skill_markdown(skill_dir):
            for mention in _mentions(md_file):
                assert _mention_exists(skill_dir, md_file, mention), (
                    f"{md_file.name}: `{mention}` does not exist"
                    " (a user-project file? add it to _PROJECT_FILES)"
                )

    def test_references_one_level_deep(self, skill_dir: Path) -> None:
        references = skill_dir / "references"
        assert not [p for p in references.rglob("*") if p.is_dir()]
        skill_md = skill_dir / "SKILL.md"
        for target in [*_relative_links(skill_md), *_mentions(skill_md)]:
            assert len(Path(target).parts) <= 2, f"{target} is nested"

    def test_every_reference_is_named_in_skill_md(self, skill_dir: Path) -> None:
        """A reference is named in ``SKILL.md``, except a page of the message
        reference (``messages-<topic>.md``, ``messages-values-a-j.md``): the body
        is at its size cap, so ``messages.md`` (named there) links each page
        instead."""
        orphans = _orphaned_references(skill_dir)
        assert not orphans, f"orphaned: {orphans}"

    def test_every_body_pointer_says_when_to_read(self, skill_dir: Path) -> None:
        """A sentence naming ``references/x.md`` states a condition, so the
        reference is read on demand (a bare link list is read never or always).
        """
        body = _body(skill_dir / "SKILL.md")
        assert "references/" in body, "guard would pass vacuously"
        for sentence in _SENTENCE_RE.split(_FENCE_RE.sub("", body)):
            if "references/" in sentence:
                assert _CONDITION_RE.search(sentence), (
                    f"no condition near the pointer: {sentence.strip()[:80]!r}"
                )


@pytest.mark.parametrize(
    ("body", "index", "expected"),
    [
        ("see references/messages.md", "[x](messages-a.md#c)", []),
        ("see references/messages.md", "no links", ["messages-a.md"]),
        ("no pointer", "[x](messages-a.md#c)", ["messages-a.md", "messages.md"]),
    ],
    ids=["linked", "unlinked", "index-unnamed"],
)
def test_a_message_page_is_reachable_only_through_a_named_linked_index(
    tmp_path: Path, body: str, index: str, expected: list[str]
) -> None:
    refs = tmp_path / "references"
    refs.mkdir()
    (tmp_path / "SKILL.md").write_text(body, encoding="utf-8")
    (refs / "messages.md").write_text(index, encoding="utf-8")
    (refs / "messages-a.md").write_text("page", encoding="utf-8")
    assert _orphaned_references(tmp_path) == expected
