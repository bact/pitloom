# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2027-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A text is masked once where several lines name it
(:func:`pitloom.core.unkept_params.masks_remembered`), and nothing of it is
kept after.

See also: tests/core/url_masking/ (the masker).
"""

from __future__ import annotations

import logging
from collections import Counter
from contextvars import copy_context
from typing import Any

import pytest

from pitloom.core import unkept_params
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.unkept_params import masks_remembered, shown_masked
from pitloom.core.url_masking import masked_given_path
from pitloom.export._spdx3_credentials import check_graph_credentials

_STRONG = "https://u:made-up@h.example/a"
_WEAK = "https://h.example/a?key=made-up"


@pytest.fixture(name="masked")
def _masked(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    """How many times each text is given to the masker."""
    counts: Counter[str] = Counter()
    mask = masked_given_path

    def counted(text: str) -> str:
        counts[text] += 1
        return mask(text)

    monkeypatch.setattr(unkept_params, "masked_given_path", counted)
    return counts


def _graph(*values: str) -> list[dict[str, Any]]:
    return [
        {
            "type": "software_Package",
            "spdxId": f"https://e.example/p{at}",
            "software_downloadLocation": value,
        }
        for at, value in enumerate(values)
    ]


@pytest.mark.parametrize("value", [_STRONG, _WEAK], ids=["strong", "weak"])
@pytest.mark.parametrize("refuse", [False, True], ids=["warn", "refuse"])
def test_a_check_masks_each_text_once_and_keeps_none(
    masked: Counter[str], caplog: pytest.LogCaptureFixture, value: str, refuse: bool
) -> None:
    graph = _graph(value, value + "/b")
    policy = CredentialPolicy(refuse=refuse)
    for _ in range(2):  # the second check remembers nothing of the first
        masked.clear()
        caplog.clear()
        try:
            check_graph_credentials(graph, policy)
        except ValueError:
            assert refuse
        assert masked[value] == 1 and set(masked.values()) == {1}
        said = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
        assert len(said) == 2 and "made-up" not in " ".join(said)
        assert unkept_params._MASKED.get() is None  # pylint: disable=protected-access


def test_it_is_forgotten_when_the_block_raises() -> None:
    with pytest.raises(KeyboardInterrupt), masks_remembered():
        shown_masked(_STRONG)
        raise KeyboardInterrupt
    assert unkept_params._MASKED.get() is None  # pylint: disable=protected-access


def test_a_context_copied_in_the_block_keeps_nothing_after_it() -> None:
    with masks_remembered():
        shown_masked(_STRONG)
        copied = copy_context()
        known = copied[unkept_params._MASKED]  # pylint: disable=protected-access
        assert known
    assert not known


@pytest.mark.parametrize(
    ("text", "calls"),
    [
        ("https://h.example/a", 2),  # as written, then as it is: no third time
        ("https://h.example/\\u0061", 2),
        (r"https\u003a//u:made-up@h.example", 3),
        ("https://h.example/a\tb", 3),  # without the tab it is another text
    ],
    ids=["plain", "escape", "escaped-secret", "tab"],
)
def test_a_reading_that_changes_nothing_is_masked_once(
    masked: Counter[str], text: str, calls: int
) -> None:
    shown = shown_masked(text)
    assert masked.total() == calls
    with masks_remembered():
        assert shown_masked(text) == shown_masked(text) == shown
