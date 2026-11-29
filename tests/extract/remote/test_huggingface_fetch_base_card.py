# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The frontmatter of a base model's card as
:func:`~pitloom.extract.remote.huggingface_fetch.read_base_card` gives it:
``tags`` as the Hub's card data gives them, a card with no frontmatter as
stating nothing, a repository with no card as absent, a card not read as
``None``.

See also: tests/extract/remote/test_huggingface_fetch.py (the other raw
fetch helpers), tests/extract/remote/test_huggingface_base.py (its caller).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import create_autospec

import pytest

from pitloom.extract.remote._hub_files import HubFiles
from pitloom.extract.remote.huggingface_fetch import read_base_card

pytestmark = pytest.mark.platform


def _hub(path: Path | None, failed: bool = False) -> Any:
    hub = create_autospec(HubFiles, instance=True)
    hub.read_checked.return_value = (path, failed)
    return hub


@pytest.mark.parametrize(
    ("card", "expected"),
    [
        pytest.param("tags: [a, b, a]", {"tags": ["a", "b"]}, id="repeats-dropped"),
        pytest.param("tags: solo", {"tags": ["solo"]}, id="string-is-one-tag"),
        pytest.param("tags: 5", {"tags": 5}, id="other-type-unchanged"),
        pytest.param("tags: []", {"tags": []}, id="empty-stays-empty"),
        pytest.param("license: mit", {"license": "mit"}, id="no-tags-no-key"),
        pytest.param(None, {}, id="no-frontmatter"),
    ],
)
def test_a_cards_frontmatter_is_its_card_data(
    tmp_path: Path, card: str | None, expected: dict[str, Any]
) -> None:
    readme = tmp_path / "README.md"
    readme.write_text(
        "# A model\n" if card is None else f"---\n{card}\n---\n# A model\n",
        encoding="utf-8",
    )
    hub = _hub(readme)
    assert read_base_card(hub, "org/base", "abc") == expected
    assert hub.read_checked.call_args.args == ("org/base", "README.md")
    assert hub.read_checked.call_args.kwargs["revision"] == "abc"


@pytest.mark.parametrize(("failed", "expected"), [(False, {}), (True, None)])
def test_a_card_the_repository_lacks_is_stated_nothing_and_one_not_read_is_none(
    failed: bool, expected: dict[str, Any] | None
) -> None:
    assert read_base_card(_hub(None, failed), "org/base", None) == expected
