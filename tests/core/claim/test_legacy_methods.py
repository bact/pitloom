# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the mapping of today's ``Method`` values.

The drift guards fail when the code gains a ``Method`` value the mapping
lacks. ``Method`` values are string literals in the code (there is no
public constant for them), so they are found as the existing drift guard
of the docs finds them (``tests/_provenance_methods.py``), and by the
rows of the method table of ``docs/metadata-provenance.md``.

Nothing Pitloom writes reads this module yet.

See also: ``test_legacy.py``, ``test_legacy_labels.py`` and
:mod:`pitloom.core.claim._legacy_methods`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from pitloom.core.claim import _vocab
from pitloom.core.claim._legacy import (
    LEGACY_METHODS,
    legacy_lookup,
    normalise_legacy_method,
)
from pitloom.core.claim._techniques import (
    TECHNIQUES,
    technique_class,
    technique_for_was,
)
from pitloom.core.claim.technique_names import GENERATED_TECHNIQUES
from pitloom.core.provenance import parse_provenance_value
from tests._provenance_methods import source_methods

# These tests read repository files, which a Windows checkout may hold with
# CRLF line ends (read_text() reads every line end as LF).
pytestmark = pytest.mark.platform

_ROOT = Path(__file__).parents[3]
_HEADING = "## What the `method`"
_ROW = re.compile(r"^\| `([a-z_-]+)`", re.M)
_MAPPED = {row.legacy for row in LEGACY_METHODS}
#: The files with a ``Method`` value the scan cannot read: the same list
#: as ``tests/test_provenance_method_rows.py``; a new file needs a look.
_UNSEEN = {
    "core/legacy_entry.py",
    "core/legacy_licence_entry.py",
}


def _documented() -> set[str]:
    """The ``Method`` rows of the provenance page of the docs."""
    text = (_ROOT / "docs" / "metadata-provenance.md").read_text(encoding="utf-8")
    section = text.split(_HEADING, 1)[1].split("\n## ", 1)[0]
    return set(_ROW.findall(section)) - {"method"}


#: The methods the content-fact writers, the model readers, the file content
#: type and the remote routes (the Hub, the PyPI address route) wrote before
#: the claim form: their rows stay, as the record of what each old word
#: became; no code writes them and the docs no longer list them.
_READ_ONLY = frozenset(
    {
        "array_length",
        "comma_list",
        "crfsuite_model_type",
        "derived_from_format",
        "extension_guess",
        "file_name_stem",
        "generated_from_labels",
        "hub_dataset_id",
        "latest-release",
        "lfs_pointer",
        "magika_content_detection",
        "member_count",
        "one_weight_per_feature",
        "repository_owner",
        "running-environment",
        "parsed_author_list",
        "semver_bit_packed",
        "tensor_element_sum",
    }
)

#: No code writes these either; the docs list them, as an earlier release's.
_READ_AND_LISTED = frozenset({"copyright_notice_lines", "yaml_frontmatter"})


def test_every_method_of_the_code_is_mapped() -> None:
    """A ``Method`` value the scan finds, or the docs list, is mapped."""
    found, unseen = source_methods(_ROOT / "src" / "pitloom")
    assert "licenseid_resolution" in found
    assert not found & (_READ_ONLY | _READ_AND_LISTED)
    assert {where.rsplit(":", 1)[0] for where in unseen} == _UNSEEN
    assert not {normalise_legacy_method(m) for m in found} - _MAPPED
    assert not _documented() - _MAPPED
    assert len(_documented()) == 13


def test_no_method_row_is_stale() -> None:
    """A mapped value is written by the code, still (the 25 of the docs),
    but the rows kept to read an earlier release's text."""
    text = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted((_ROOT / "src" / "pitloom").rglob("*.py"))
        if "core/claim" not in p.as_posix()
    )
    unwritten = {m for m in _MAPPED - _READ_ONLY if m not in text}
    assert unwritten == _READ_AND_LISTED
    assert _READ_ONLY <= _MAPPED
    assert _MAPPED - _READ_ONLY == _documented()


def test_generated_techniques_are_synthesized() -> None:
    """The techniques whose value a fragment's replaces are registered
    ``synthesized``, as the rows of their old words are."""
    for technique in sorted(GENERATED_TECHNIQUES):
        assert technique_class(technique) == _vocab.SYNTHESIZED
    for legacy in ("generated_from_labels", "derived_from_format"):
        rows = legacy_lookup("method", legacy)
        assert [row.technique for row in rows][0] in GENERATED_TECHNIQUES


def test_techniques_agree_with_the_registry() -> None:
    """The technique of a row is registered, in the row's class, and the
    registry's ``was`` of the legacy value names the technique of one of
    its rows (a value read two ways may have two techniques)."""
    for row in LEGACY_METHODS:
        if row.technique is None:
            continue
        registered = technique_class(row.technique)
        assert registered is not None, row.legacy
        if row.lands_on == "claim":
            assert registered == row.method_class, row.legacy
        was = technique_for_was(row.legacy)
        if was is not None:
            named = {r.technique for r in legacy_lookup("method", row.legacy)}
            assert was.name in named, row.legacy
    assert technique_for_was("synthetic environment root") is not None


def test_every_old_value_of_the_registry_is_mapped() -> None:
    """Each ``was`` of a technique is a mapped method (or the evidence
    ``measured_stat``, or the long text of the stand-in)."""
    old = {normalise_legacy_method(w) for t in TECHNIQUES for w in t.was}
    old -= {"measured_stat", "synthetic environment root"}
    assert not old - _MAPPED


@pytest.mark.parametrize(
    ("legacy", "lands_on"),
    [
        ("latest-release", "rule"),
        ("running-environment", "rule"),
        ("synthetic", "stand-in"),
        ("licenseid_resolution", "change"),
    ],
)
def test_values_that_are_no_method(legacy: str, lands_on: str) -> None:
    """A selection fact, a stand-in and a change step are not classes."""
    rows = legacy_lookup("method", legacy)
    assert [row.lands_on for row in rows] == [lands_on]
    assert rows[0].method_class is None
    assert rows[0].asserter is None
    assert rows[0].basis is None


@pytest.mark.parametrize(
    ("legacy", "variants"),
    [
        ("tensor_element_sum", {"file route", "Hub route"}),
        ("hub_dataset_id", {"name", "location", "GGUF name", "GGUF location"}),
        (
            "licenseid_detection",
            {
                "the element's own text",
                "a text or file table of the manifest",
                "a text or file table as a build backend resolved it",
                "any other text",
            },
        ),
        ("array_length", {"each element met", "stated by the head"}),
    ],
    ids=["tensor", "dataset", "licence", "array"],
)
def test_a_value_read_two_ways_has_a_row_for_each(
    legacy: str, variants: set[str]
) -> None:
    """The variants of one legacy value are distinct and all named."""
    rows = legacy_lookup("method", legacy)
    assert {row.variant for row in rows} == variants
    triples = {(row.asserter, row.basis, row.method_class) for row in rows}
    assert len(triples) == 2


def test_an_array_length_the_header_states_is_the_originators() -> None:
    """An array whose elements were each met is Pitloom's ``element-count``,
    ``measured``; any other length (elements passed as one block, or a
    read that stopped inside the array, ``Evidence: declared``) is the
    count the array's head states: the originator's, read. No row makes
    such a count Pitloom's derivation."""
    rows = {row.variant: row for row in legacy_lookup("method", "array_length")}
    facets = {
        variant: (row.asserter, row.basis, row.method_class, row.technique)
        for variant, row in rows.items()
    }
    assert facets == {
        "each element met": ("sbom-tool", "measured", "derived", "element-count"),
        "stated by the head": ("originator", "declared", "read", "stated-count"),
    }
    features = legacy_lookup("method", "one_weight_per_feature")
    assert [
        (row.asserter, row.basis, row.method_class, row.technique) for row in features
    ] == [facets["stated by the head"]]
    assert {row.source_kind for row in rows.values()} == {"artifact-content"}


def test_a_location_qualifier_in_brackets_leaves_the_method_found() -> None:
    """A ``Field`` with a qualifier in brackets keeps it, and the
    ``Method`` of the same string finds its rows."""
    text = (
        "Source: m.safetensors | Field: tensor shapes (header only)"
        " | Method: tensor_element_sum"
    )
    parsed = parse_provenance_value(text)
    assert parsed["location"] == "tensor shapes (header only)"
    rows = legacy_lookup("method", parsed["method"])
    assert {row.variant for row in rows} == {"file route", "Hub route"}
    assert legacy_lookup("method", "tensor_element_sum (header only)") == rows
