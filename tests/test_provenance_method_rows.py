# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift-guard: every provenance ``Method`` tag in the source has a docs row.

The ``docs/metadata-provenance*.md`` pages list the ``method`` values in one
table. A new ``Method`` value in ``src/pitloom`` without a row there goes
unnoticed, so this scans the source (:mod:`tests._provenance_methods`: a
literal outside a docstring, a ``provenance_segment`` or ``LegacyForm``
call, a constant) and checks the table, wherever among those pages it is.
The values the scan finds are pinned too, so a value that leaves the
source (or that the scan stops seeing) fails as well. The content-fact
writers write a claim string (``Method: derived``), no ``Method`` word:
the rows of their old words (``tensor_element_sum``, ``array_length``,
``member_count``, ``one_weight_per_feature``, ``lfs_pointer``) and that of
the environment root (``synthetic``) stay in the table for reading old
text, and need no source value.

See also: :mod:`tests.test_docs_links` for the other docs drift-guards.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests._docs_scan import REPO_ROOT
from tests._provenance_methods import source_methods

_DOCS = sorted((REPO_ROOT / "docs").glob("metadata-provenance*.md"))
_HEADING = "## What the `method`"
_ROW_RE = re.compile(r"^\| `([a-z_-]+)`", re.M)
#: Files with a ``provenance_segment(x, "Method", <value>)`` whose value the
#: scan cannot read (a variable, a record's attribute, text built at run
#: time). A new file here needs a look: add its values to :data:`_DYNAMIC`.
_UNSEEN_FILES = {
    "_loom_claims.py",  # "inspect_caller (...)", through a LegacyForm
    "core/legacy_entry.py",  # LegacyForm.method: each writer's own word
    "core/legacy_licence_entry.py",  # LicenceForm.method: the same
}
#: Every ``Method`` value the scan finds in ``src/pitloom``.
_SCANNED = [
    "copyright_notice_lines",
    "licenseid_detection",
    "licenseid_resolution",
    "yaml_frontmatter",
]
#: Tags the scan cannot see: ``extract/lock/cascade.py`` passes
#: ``pinned_requirements`` and ``resolved_lockfile`` in a record;
#: ``_loom_claims.py`` passes ``inspect_caller`` in a :class:`LegacyForm`.
_DYNAMIC = {"inspect_caller", "pinned_requirements", "resolved_lockfile"}


def _documented_methods() -> set[str]:
    """The rows of the method table, read from every provenance page."""
    texts = [path.read_text(encoding="utf-8") for path in _DOCS]
    sections = [text.split(_HEADING, 1)[1] for text in texts if _HEADING in text]
    assert len(sections) == 1, f"{len(sections)} method tables in {_DOCS}"
    return set(_ROW_RE.findall(sections[0].split("\n## ", 1)[0]))


def test_every_method_tag_has_a_docs_row() -> None:
    """A ``Method`` value in ``src/`` is documented in the method table."""
    documented = _documented_methods()
    methods, unseen = source_methods(REPO_ROOT / "src" / "pitloom")
    assert sorted(methods) == _SCANNED
    assert not (methods | _DYNAMIC) - documented
    assert {where.rsplit(":", 1)[0] for where in unseen} == _UNSEEN_FILES


@pytest.mark.platform  # writes and reads a source file
def test_the_scan_reads_code_not_prose(tmp_path: Path) -> None:
    """A docstring or a comment is never a ``Method`` value; each call
    spelling is, by literal or by constant; any other value is unseen."""
    source = (
        '"""Method: in_a_docstring"""\n'
        "# Method: in_a_comment\n"
        'KW = "by_keyword"\n'
        "def f(x):\n"
        '    """Method: in_a_function_docstring"""\n'
        '    LegacyForm("positional")\n'
        "    LegacyForm(method=KW)\n"
        '    LegacyForm(None, evidence="declared")\n'
        "    LegacyForm(evidence=KW)\n"
        '    provenance_segment(x, "Method", x)\n'
        '    return "Source: a | Method: in_code"\n'
    )
    (tmp_path / "m.py").write_text(source, encoding="utf-8")
    methods, unseen = source_methods(tmp_path)
    assert methods == {"positional", "by_keyword", "in_code"}
    assert unseen == ["m.py:10"]
