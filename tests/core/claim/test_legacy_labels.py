# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the mapping of today's source labels and segment keys.

The drift guards fail when the code writes a label or a key the mapping
lacks. Public constants are imported; a label that is only a string
literal in the code is found by reading the syntax tree of ``src/pitloom``
(no private name is reached into); a label built at run time (a file name)
is a ``pattern`` row and cannot be listed.

Nothing Pitloom writes reads this module yet.

See also: ``test_legacy.py``, ``test_legacy_methods.py`` and
:mod:`pitloom.core.claim._legacy_labels`.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from pitloom.assemble._generators_pypi import PYPI_INDEX
from pitloom.assemble.spdx3._provenance_encoders import (
    DEPLOYED_PACKAGE_SOURCE,
    INSTALLED_DEPENDENCY_SOURCE,
)
from pitloom.assemble.spdx3.provenance_acquisition import (
    DOWNLOADED_FILE_SOURCE,
    WHEEL_FILENAME_SOURCE,
)
from pitloom.core.claim import _vocab
from pitloom.core.claim._legacy_labels import (
    LEGACY_KEYS,
    LEGACY_LABELS,
    UNMAPPED_LABELS,
)
from pitloom.core.provenance import PROVENANCE_SEGMENT_KEYS
from pitloom.extract._license_detect import CITATION_CFF, CODEMETA_JSON
from pitloom.extract.lock.common import POETRY_LOCK_SOURCE_NAME
from pitloom.extract.remote.pypi_url import PYPI_JSON_API

# These tests read repository files, which a Windows checkout may hold with
# CRLF line ends (read_text() reads every line end as LF).
pytestmark = pytest.mark.platform

_SRC = Path(__file__).parents[3] / "src" / "pitloom"
_PREFIX = "Source: "
_FIXED = {row.legacy for row in LEGACY_LABELS if not row.pattern}
_UNMAPPED = {row.legacy for row in UNMAPPED_LABELS}
#: Labels an AI agent writes by the skills' instructions, not the code.
_FROM_SKILLS = {"SBOM author", "AI agent", "<agent> (<vendor>)"}
#: Labels an earlier release wrote and no code writes now (a model's
#: name from its file's name is a claim of that file; pipdeptree's
#: package and a bundled library are claims): the rows stay, to read
#: that release's text.
_READ_ONLY = {
    "Pitloom generator",
    "pipdeptree (deployed environment)",
    "Phantom dependency bundled in distribution artifact",
}


def _sources() -> list[Path]:
    return [p for p in sorted(_SRC.rglob("*.py")) if "core/claim" not in p.as_posix()]


def _docstring_ids(tree: ast.AST) -> set[int]:
    """The ``id`` of each docstring constant of *tree*."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(
            node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                found.add(id(first.value))
    return found


def _written_labels() -> set[str]:
    """The label of every non-docstring string that starts ``Source: `` in
    the code, and the constant first argument of ``provenance_source``."""
    labels: set[str] = set()
    for path in _sources():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        skip = _docstring_ids(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and id(node) not in skip:
                text = node.value
                if isinstance(text, str) and text.startswith(_PREFIX):
                    labels.add(text[len(_PREFIX) :].split(" |")[0].strip())
            elif isinstance(node, ast.Call) and node.args:
                name = getattr(node.func, "id", getattr(node.func, "attr", ""))
                first = node.args[0]
                if name == "provenance_source" and isinstance(first, ast.Constant):
                    labels.add(str(first.value))
    labels.discard("")
    return labels


def test_every_written_label_is_mapped_or_reported() -> None:
    """A label literal of the code is a fixed row or an unmapped one."""
    written = _written_labels()
    assert {"pyproject.toml", "Hugging Face Hub", "lock file", "unknown"} <= written
    assert not written - _FIXED - _UNMAPPED


def test_label_constants_are_mapped() -> None:
    """The public label constants of the code are fixed rows."""
    constants = {
        INSTALLED_DEPENDENCY_SOURCE,
        DEPLOYED_PACKAGE_SOURCE,
        DOWNLOADED_FILE_SOURCE,
        WHEEL_FILENAME_SOURCE,
        PYPI_JSON_API,
        PYPI_INDEX,
        POETRY_LOCK_SOURCE_NAME,
        CITATION_CFF,
        CODEMETA_JSON,
    }
    assert len(constants) == 9
    assert constants <= _FIXED


def test_every_fixed_label_is_still_in_the_code() -> None:
    """A mapped fixed label that no code writes is a stale row."""
    text = "\n".join(p.read_text(encoding="utf-8") for p in _sources())
    stale = [
        label
        for label in sorted((_FIXED | _UNMAPPED) - _FROM_SKILLS - _READ_ONLY)
        if label not in text
    ]
    assert not stale


def test_labels_of_the_skills_are_still_in_the_skills() -> None:
    """The labels only an agent writes are in the skills' texts."""
    skills = _SRC.parents[1] / "skills"
    files = sorted(skills.rglob("*.md"))
    text = "\n".join(p.read_text(encoding="utf-8") for p in files)
    assert _FROM_SKILLS <= _UNMAPPED
    for label in ("Source: SBOM author", "Source: AI agent", "(<vendor>)"):
        assert label in text


def test_label_rows_land_on_a_kind_or_on_no_source() -> None:
    """Each label row has a source kind, except the one with no source."""
    for row in LEGACY_LABELS:
        assert row.family == "label"
        if row.lands_on == "no-source":
            assert row.source_kind is None
            assert row.legacy == "Pitloom generator"
        else:
            assert row.lands_on == "source-kind"
            assert row.source_kind in _vocab.SOURCE_KINDS


def test_a_label_is_not_both_mapped_and_unmapped() -> None:
    assert not {row.legacy for row in LEGACY_LABELS} & _UNMAPPED
    assert len(_UNMAPPED) == len(UNMAPPED_LABELS)
    assert all(row.reason for row in UNMAPPED_LABELS)


@pytest.mark.parametrize(
    ("legacy", "kind"),
    [
        ("pyproject.toml", "manifest"),
        ("Hatchling build backend", "build-backend"),
        ("sdist PKG-INFO", "core-metadata"),
        ("uv.lock", "lock-file"),
        ("requirements.txt", "pin-file"),
        ("installed metadata", "environment"),
        ("PyPI JSON API", "registry"),
        ("wheel filename", "artifact-name"),
        ("downloaded file", "artifact-content"),
        ("README.md", "card"),
        ("CITATION.cff", "package-file"),
    ],
    ids=lambda v: v.split()[0],
)
def test_label_kinds_follow_source_md(legacy: str, kind: str) -> None:
    """The kind of a fixed label is the one of the table of source.md."""
    rows = [row for row in LEGACY_LABELS if row.legacy == legacy]
    assert [row.source_kind for row in rows] == [kind]


def test_keys_cover_every_segment_key() -> None:
    """The keys of the code are the 15 rows: the 11 segment keys, Source,
    Evidence, Reason, and the numbered family."""
    mapped = {row.legacy for row in LEGACY_KEYS}
    assert PROVENANCE_SEGMENT_KEYS | {"Source", "Evidence", "Reason"} <= mapped
    assert len(LEGACY_KEYS) == 15
    assert mapped - PROVENANCE_SEGMENT_KEYS - {"Source", "Evidence", "Reason"} == {
        "Resolution-<n> / Expansion-<n>"
    }


@pytest.mark.parametrize(
    ("legacy", "new"),
    [
        ("Field", ("Location",)),
        ("File", ("Container",)),
        ("Normalized-From", ("Written",)),
        ("Deprecated-License-Id", ("Superseded",)),
        ("Method", ("Method", "Technique")),
        ("Role", ("Asserter", "Basis")),
        ("Evidence", ("Basis",)),
    ],
)
def test_renamed_keys(legacy: str, new: tuple[str, ...]) -> None:
    """The renames of renames-and-migration.md, "Keys"."""
    rows = [row for row in LEGACY_KEYS if row.legacy == legacy]
    assert [row.keys for row in rows] == [new]
    assert all(row.lands_on == "keys" for row in rows)
