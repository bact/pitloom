# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The placeholder words of a name, an author and a version: one table
(:mod:`pitloom.core.placeholder_words`), read alike by every field's
helper.

See also: ``tests/extract/project/test_placeholder_version.py`` (a
version on each surface).
"""

from __future__ import annotations

import pytest

from pitloom.core.document import placeholder_name, stated_name
from pitloom.core.placeholder_words import (
    PlaceholderField,
    is_placeholder_word,
    noted_version,
    stated_version,
)
from pitloom.core.project import ProjectMetadata
from pitloom.extract.authors import is_unset_placeholder

#: (value, whether it is the placeholder word of each field)
_CASES = [
    ("UNKNOWN", True),
    (" UNKNOWN\t", True),
    ("unknown", False),
    ("Unknown", False),
    ("0.0.0", False),
    ("", False),
    ("NOASSERTION", False),
    (None, False),
    (1, False),
]
_FIELDS: tuple[PlaceholderField, ...] = ("name", "author", "version")
_IDS = [
    "word",
    "spaces",
    "lower",
    "title",
    "zero",
    "empty",
    "noassertion",
    "none",
    "int",
]


@pytest.mark.parametrize(("value", "placeholder"), _CASES, ids=_IDS)
def test_one_table_for_name_author_and_version(
    value: object, placeholder: bool
) -> None:
    assert [is_placeholder_word(field, value) for field in _FIELDS] == [placeholder] * 3
    assert placeholder_name(value) is placeholder
    assert is_unset_placeholder(value) is placeholder


@pytest.mark.parametrize(("value", "placeholder"), _CASES, ids=_IDS)
def test_stated_version_keeps_any_other_value_as_read(
    value: object, placeholder: bool
) -> None:
    assert stated_version(value) == (None if placeholder else value)


def test_stated_name_refuses_the_word() -> None:
    assert stated_name(" UNKNOWN ") is None
    assert stated_name(" unknown ") == "unknown"


def test_noted_version_names_only_a_file_that_stated_the_word() -> None:
    metadata = ProjectMetadata(name="p")
    assert noted_version(metadata, None, "a") is None
    assert noted_version(metadata, "1.0", "b") == "1.0"
    assert noted_version(metadata, " UNKNOWN", "c") is None
    assert metadata.version_placeholder_files == ("c",)
