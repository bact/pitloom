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
``member_count``, ``one_weight_per_feature``, ``lfs_pointer``) stay in the
table for reading old text, and need no source value.

See also: :mod:`tests.test_docs_links` for the other docs drift-guards.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from pitloom.core.legacy_entry import stand_in_entry
from pitloom.extract.env import root_stand_ins
from tests._docs_scan import REPO_ROOT
from tests._provenance_methods import source_methods

_DOCS = sorted((REPO_ROOT / "docs").glob("metadata-provenance*.md"))
_HEADING = "## What the `method`"
_ROW_RE = re.compile(r"^\| `([a-z_-]+)`", re.M)
#: Files with a ``provenance_segment(x, "Method", <value>)`` whose value the
#: scan cannot read (a variable, a record's attribute, text built at run
#: time). A new file here needs a look: add its values to :data:`_DYNAMIC`.
_UNSEEN_FILES = {
    "_loom_caller.py",  # "inspect_caller (...)": seen as a literal
    "assemble/spdx3/provenance_acquisition.py",  # chosen_by: latest-release
    "core/legacy_entry.py",  # LegacyForm.method: each writer's own word
    "core/legacy_licence_entry.py",  # LicenceForm.method: the same
    "core/lock_origin.py",  # the lock cascade's method
    "extract/project/_setup_cfg_directives.py",  # the caller's method
    "extract/project/pdm.py",  # text built at run time
}
#: Every ``Method`` value the scan finds in ``src/pitloom``.
_SCANNED = [
    "comma_list",
    "copyright_notice_lines",
    "crfsuite_model_type",
    "derived_from_format",
    "extension_guess",
    "file_name_stem",
    "flit_dynamic_metadata",
    "generated_from_labels",
    "hub_dataset_id",
    "inspect_caller",
    "latest-release",
    "licenseid_detection",
    "licenseid_resolution",
    "magika_content_detection",
    "parsed_author_list",
    "repository_owner",
    "resolved_lockfile",
    "semver_bit_packed",
    "yaml_frontmatter",
]
#: Tags the scan cannot see: ``extract/lock/cascade.py`` passes
#: ``pinned_requirements`` in a record; ``extract/env.py`` writes the old
#: word of ``stand-in-root`` (``synthetic environment root``, documented by
#: its first word) through ``legacy_entry.stand_in_entry``.
_DYNAMIC = {"pinned_requirements", "synthetic"}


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


def test_the_dynamic_root_word_is_still_written() -> None:
    """``synthetic`` is in :data:`_DYNAMIC` because no literal carries it:
    the environment root still writes it."""
    words = {stand_in_entry(s, "x").split("Method: ", 1)[1] for s in root_stand_ins()}
    assert {word.split()[0] for word in words} == {"synthetic"} <= _DYNAMIC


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
