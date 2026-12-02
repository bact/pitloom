# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The id the Hub names a repository by
(:func:`~pitloom.extract.remote._hub_api.hub_named_id`: a server's text,
taken only when it is a repository id), the id a model is named by in the
SBOM (:func:`~pitloom.extract.remote._hub_api.hub_model_name`: the Hub's
spelling of the id given, never another id), and the line that says either.

See also: tests/extract/remote/test_hub_api.py (the Hub API failures),
tests/id_registry/test_hub_model_identity.py (the identity on every surface).
"""

from __future__ import annotations

import logging
from typing import Any
from unittest.mock import patch

import pytest
from huggingface_hub import ModelInfo

from pitloom.extract.remote._hub_api import hub_model_name, hub_named_id
from pitloom.extract.remote.huggingface_fetch import _fetch_all_hf_data
from tests.extract.remote.hf_patches._hf_patches_base import fake_hub


@pytest.mark.parametrize(
    ("info", "named"),
    [
        ({"id": "org-a/llama"}, "org-a/llama"),  # another letter case
        ({"id": "new-org/llama-2"}, "new-org/llama-2"),  # moved or renamed
        ({"id": "gpt2"}, "gpt2"),
        ({}, "Org-A/Llama"),  # no answer: as typed
        ({"id": ""}, "Org-A/Llama"),
        ({"id": None}, "Org-A/Llama"),
        ({"id": ["org-a/llama"]}, "Org-A/Llama"),
        ({"id": "a/b--c"}, "Org-A/Llama"),  # a server's text that is no id
        ({"id": "o/m\nWARNING: forged"}, "Org-A/Llama"),
        ({"id": "https://evil.example/o/m"}, "Org-A/Llama"),
    ],
)
def test_the_hub_names_a_repository_only_by_a_repository_id(
    info: dict[str, Any], named: str
) -> None:
    assert hub_named_id("Org-A/Llama", info) == named


@pytest.mark.parametrize(
    ("typed", "named", "name"),
    [
        ("Org-A/Llama", "org-a/llama", "org-a/llama"),  # letter case only
        ("GPT2", "gpt2", "gpt2"),
        ("gpt2", "openai-community/gpt2", "gpt2"),  # moved: as given
        ("Org-A/Llama", "org-b/llama", "Org-A/Llama"),
        ("org-a/llama", "org-a/llama-2", "org-a/llama"),
        ("Org-A/Llama", "Org-A/Llama", "Org-A/Llama"),  # no answer, or the same
    ],
)
def test_a_model_takes_the_hubs_id_only_in_another_letter_case(
    typed: str, named: str, name: str
) -> None:
    assert hub_model_name(typed, named) == name


_CASE = (
    "INFO",
    "URL=https://huggingface.co/Org-A/Llama: the Hub names this model "
    "https://huggingface.co/org-a/llama, in another letter case; named as the "
    "Hub spells it",
    "url-moved/hub-id-case",
)
_MOVED = (
    "WARNING",
    "URL=https://huggingface.co/Org-A/Llama: named by the id as given; the Hub "
    "names this model by another id, https://huggingface.co/new-org/llama-2",
    "url-moved/hub-id",
)


@pytest.mark.parametrize(
    ("named", "said"),
    [
        ("org-a/llama", [_CASE]),
        ("new-org/llama-2", [_MOVED]),
        ("Org-A/Llama", []),  # as typed: nothing to say
    ],
    ids=["case", "moved", "same"],
)
def test_a_model_is_read_from_the_repository_as_the_hub_names_it(
    named: str, said: list[tuple[str, str, str]], caplog: pytest.LogCaptureFixture
) -> None:
    """``model_info()`` answers with the Hub's own id: every file is then
    downloaded from that repository, said once before the first."""
    build: Any = ModelInfo
    info = build(id=named, sha="a" * 40)
    hub = fake_hub()
    caplog.set_level(logging.INFO, logger="pitloom")
    with patch("huggingface_hub.model_info", return_value=info) as request:
        data = _fetch_all_hf_data(hub, "Org-A/Llama")
    request.assert_called_once()
    assert request.call_args.args == ("Org-A/Llama",)  # asked as typed
    assert data["hub_info"]["id"] == named
    assert hub.read.call_count == 4  # the card and three JSON files
    assert {call.args[0] for call in hub.read.call_args_list} == {named}
    lines = [
        (r.levelname, r.getMessage(), getattr(r, "pitloom_code", None))
        for r in caplog.records
    ]
    assert lines == said
