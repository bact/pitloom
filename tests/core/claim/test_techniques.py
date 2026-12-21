# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the technique registry of the claim model.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._techniques`, ``test_reasons.py``.
"""

from __future__ import annotations

import dataclasses
import re

import pytest

from pitloom.core.claim import _vocab
from pitloom.core.claim._techniques import (
    TECHNIQUE_POINTER_OID,
    TECHNIQUE_STATED_COUNT,
    TECHNIQUES,
    TECHNIQUES_BY_NAME,
    Technique,
    technique_class,
    technique_for_was,
    techniques_of_class,
)

_KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_BASIS_WORDS = {"detected", "declared", "inferred", "measured"}

#: The registry of method.md, "Techniques", by class (the page's names).
_PAGE = {
    "read": ["file-directive", "pointer-oid", "stated-count"],
    "parsed": [
        "module-attribute",
        "module-docstring",
        "call-keyword",
        "list-split",
        "copyright-lines",
        "url-path",
    ],
    "matched": ["license-text", "content-type", "installed-requirement-match"],
    "derived": [
        "content-hash",
        "file-stat",
        "byte-count",
        "tensor-element-sum",
        "element-count",
        "packed-version",
        "code-lookup",
        "caller-frame",
        "format-signature",
        "environment-inspection",
    ],
    "synthesized": [
        "file-name-stem",
        "file-extension",
        "format-implied",
        "label-summary",
        "identifier-composition",
        "vcs-tag",
        "stand-in-root",
        "bundled-library",
        "library-file-suffix",
        "template-composition",
    ],
}


#: The techniques of model provenance and of a model's format, each with
#: its class.
_MODEL = {
    "relation-implied": "synthesized",
    "same-folder-grouping": "synthesized",
    "weight-comparison": "matched",
    "architecture-comparison": "matched",
    "conventional-file-name": "synthesized",
}


def test_names_are_unique_kebab_and_use_no_basis_word() -> None:
    names = [t.name for t in TECHNIQUES]
    assert len(names) == len(set(names))
    assert set(TECHNIQUES_BY_NAME) == set(names)
    for name in names:
        assert _KEBAB.match(name)
        assert not set(name.split("-")) & _BASIS_WORDS


def test_every_technique_has_a_valid_class_and_a_definition() -> None:
    for entry in TECHNIQUES:
        assert entry.method_class in _vocab.METHOD_CLASSES
        assert entry.definition.strip()


@pytest.mark.parametrize("method_class", sorted(_PAGE))
def test_page_techniques_are_registered_in_their_class(method_class: str) -> None:
    registered = [t.name for t in techniques_of_class(method_class)]
    assert set(_PAGE[method_class]) <= set(registered)


def test_registry_is_the_page_plus_model_words_and_stand_ins() -> None:
    page = {name for names in _PAGE.values() for name in names}
    extra = {t.name for t in TECHNIQUES} - page
    assert extra == {
        _vocab.TECHNIQUE_LICENSE_NAME,
        "tag-prefix",
        "first-paragraph",
        "stand-in-name",
        "stand-in-version",
        "stand-in-created",
        *_MODEL,
    }
    for name, method_class in _MODEL.items():
        assert TECHNIQUES_BY_NAME[name].method_class == method_class
        # final by the owner's rulings of 2026-12-17, -20 and -21, but for
        # the format-fact word, not yet ruled
        provisional = name == _vocab.TECHNIQUE_CONVENTIONAL_FILE_NAME
        assert (name in _vocab.PROVISIONAL) is provisional
        definition = TECHNIQUES_BY_NAME[name].definition
        assert ("(provisional name)" in definition) is provisional
        assert not TECHNIQUES_BY_NAME[name].was  # no released word to replace
    for name in (_vocab.TECHNIQUE_LICENSE_NAME, "tag-prefix", "first-paragraph"):
        assert TECHNIQUES_BY_NAME[name].method_class == "parsed"
    for name in (TECHNIQUE_POINTER_OID, TECHNIQUE_STATED_COUNT):
        assert TECHNIQUES_BY_NAME[name].method_class == "read"
        assert name not in _vocab.PROVISIONAL  # ruled 2026-12-08


def test_stand_in_techniques_are_synthesized() -> None:
    for name in _vocab.STAND_IN_TECHNIQUES:
        assert technique_class(name) == "synthesized"
    placeholders = {t.name for t in TECHNIQUES if t.name.startswith("stand-in-")}
    assert placeholders == set(_vocab.STAND_IN_TECHNIQUES)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("file-directive", "read"),
        ("license-text", "matched"),
        ("caller-frame", "derived"),
        ("no-such-technique", None),
        ("", None),
    ],
    ids=["read", "matched", "derived", "unknown", "empty"],
)
def test_technique_class(name: str, expected: str | None) -> None:
    assert technique_class(name) == expected


def test_techniques_of_class_is_in_registry_order_and_empty_if_unknown() -> None:
    parsed = techniques_of_class("parsed")
    names = [t.name for t in parsed]
    assert names[: len(_PAGE["parsed"])] == _PAGE["parsed"]
    assert {"tag-prefix", "first-paragraph"} <= set(names)
    assert all(t.method_class == "parsed" for t in parsed)
    assert not techniques_of_class("nope")


@pytest.mark.parametrize(
    ("old", "name"),
    [
        ("licenseid_detection", "license-text"),
        ("dynamic_extraction", "module-attribute"),
        ("parsed_author_list", "list-split"),
        ("synthetic environment root", "stand-in-root"),
        ("measured_stat", "file-stat"),
        ("lfs_pointer", "pointer-oid"),
        ("one_weight_per_feature", "stated-count"),  # a count a header states
        ("array_length", "element-count"),
        ("member_count", "element-count"),
    ],
    ids=[
        "match",
        "second-was",
        "list",
        "spaced",
        "stat",
        "pointer",
        "features",
        "array",
        "members",
    ],
)
def test_technique_for_was(old: str, name: str) -> None:
    found = technique_for_was(old)
    assert found is not None
    assert found.name == name


@pytest.mark.parametrize("old", ["yaml_frontmatter", "", "file-stem"])
def test_technique_for_was_none_when_no_technique_replaces_it(old: str) -> None:
    assert technique_for_was(old) is None


def test_no_old_value_is_claimed_by_two_techniques() -> None:
    olds = [w for t in TECHNIQUES for w in t.was]
    assert len(olds) == len(set(olds))


def test_byte_count_is_derived_and_claims_no_old_value() -> None:
    assert technique_class("byte-count") == "derived"
    assert not TECHNIQUES_BY_NAME["byte-count"].was
    assert technique_for_was("measured_read") is None


def test_technique_is_frozen_and_keyword_only() -> None:
    entry = Technique(name="x", method_class="read", definition="d")
    assert not entry.was
    with pytest.raises(dataclasses.FrozenInstanceError):
        entry.name = "y"  # type: ignore[misc]
    with pytest.raises(TypeError):
        # pylint: disable-next=too-many-function-args,missing-kwoa
        Technique("x", "read", "d")  # type: ignore[call-arg]
