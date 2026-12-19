# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.repeated_objects: each repeat of an object in a
list (a YAML alias) is ``None``, each item keeping its index.

See also: :mod:`tests.enrich.test_readme_base_models` (a card's aliases).
"""

from __future__ import annotations

from pitloom.core.repeated_objects import first_of_each


def test_each_repeat_of_an_object_is_none() -> None:
    text = "".join(["o/", "a"])  # one object, built at run time
    other = "".join(["o/", "a"])  # an equal text, another object
    assert text is not other
    found = first_of_each([text, 5, text, other, None, text])
    assert found == [text, 5, None, other, None, None]
    assert found[3] is other
