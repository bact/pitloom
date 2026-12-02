# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift-guard: every provenance ``Method`` tag in the source has a docs row.

The ``docs/metadata-provenance*.md`` pages list the ``method`` values in one
table. A new ``Method`` value in ``src/pitloom`` without a row there goes
unnoticed, so this scans the source (:mod:`tests._provenance_methods`: a
literal, a ``provenance_segment`` call, a constant) and checks the table,
wherever among those pages it is.

See also: :mod:`tests.test_docs_links` for the other docs drift-guards.
"""

from __future__ import annotations

import re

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
    "core/lock_origin.py",  # the lock cascade's method
    "enrich/provenance_kit/_report.py",  # the kit command that was run
    "extract/ai_model/sidecar_only.py",  # how a format was recognised
    "extract/ai_model/tokenizer_facts.py",  # the count taken
    "extract/project/_setup_cfg_directives.py",  # the caller's method
    "extract/project/pdm.py",  # text built at run time
}
#: Tags the scan cannot see: ``extract/lock/cascade.py`` passes
#: ``pinned_requirements`` in a record; the tokenizer reader passes its two
#: counts, and the readers of a format recognised but not read (a file or a
#: directory) their basis, in a variable.
_DYNAMIC = {
    "entry_count",
    "file_name_and_leading_bytes",
    "header_prefix_scan",
    "magic_bytes",
    "marker_file",
    "marker_file_name_and_leading_bytes",
    "pinned_requirements",
    "special_entry_count",
}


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
    methods |= _DYNAMIC
    # The scan found each spelling: a literal, a call, a constant.
    assert {"resolved_lockfile", "member_count", "comma_list"} <= methods
    assert not methods - documented
    assert {where.rsplit(":", 1)[0] for where in unseen} == _UNSEEN_FILES
