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

from pitloom.extract.remote import read_huggingface
from pitloom.extract.remote._hub_api import hub_model_name, hub_named_id
from pitloom.extract.remote.huggingface_fetch import _fetch_all_hf_data
from tests.extract.remote.hf_patches._hf_patches_base import (
    _patch_hf_calls,
    fake_hub,
)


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
        ({"id": "datasets/llama"}, "Org-A/Llama"),  # no model's id
        ({"id": "Docs/llama"}, "Org-A/Llama"),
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
        # A one-part id takes the new id's spelling of its name, never the id.
        ("GPT2", "openai-community/gpt2", "gpt2"),
        ("GPT2", "openai-community/Gpt2", "Gpt2"),
        ("GPT2", "openai-community/gpt2-xl", "GPT2"),
        ("Org/GPT2", "openai-community/gpt2", "Org/GPT2"),  # two parts: as given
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


_HUB = "https://huggingface.co/"
#: ``GPT2``, moved: named by the new id's spelling of its name, then moved.
_ONE_PART = [
    (
        "INFO",
        f"URL={_HUB}GPT2: the Hub names this model {_HUB}gpt2, in another "
        "letter case; named as the Hub spells it",
        "url-moved/hub-id-case",
    ),
    (
        "WARNING",
        f"URL={_HUB}gpt2: named by the id as given; the Hub names this model "
        f"by another id, {_HUB}openai-community/gpt2",
        "url-moved/hub-id",
    ),
]


@pytest.mark.parametrize(
    ("typed", "named", "said"),
    [
        ("Org-A/Llama", "org-a/llama", [_CASE]),
        ("Org-A/Llama", "new-org/llama-2", [_MOVED]),
        ("Org-A/Llama", "Org-A/Llama", []),  # as typed: nothing to say
        ("GPT2", "openai-community/gpt2", _ONE_PART),
    ],
    ids=["case", "moved", "same", "one-part-case-moved"],
)
def test_a_model_is_read_from_the_repository_as_the_hub_names_it(
    typed: str,
    named: str,
    said: list[tuple[str, str, str]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``model_info()`` answers with the Hub's own id: every file is then
    downloaded from that repository, said once before the first."""
    build: Any = ModelInfo
    info = build(id=named, sha="a" * 40)
    hub = fake_hub()
    caplog.set_level(logging.INFO, logger="pitloom")
    with patch("huggingface_hub.model_info", return_value=info) as request:
        data = _fetch_all_hf_data(hub, typed)
    request.assert_called_once()
    assert request.call_args.args == (typed,)  # asked as typed
    assert data["hub_info"]["id"] == named
    assert hub.read.call_count == 4  # the card and three JSON files
    assert {call.args[0] for call in hub.read.call_args_list} == {named}
    lines = [
        (r.levelname, r.getMessage(), getattr(r, "pitloom_code", None))
        for r in caplog.records
    ]
    assert lines == said


def test_licence_files_are_read_from_the_repository_the_hub_names() -> None:
    """A vague card licence falls back to the licence files: those of the
    repository the Hub names, as every other file is, while the model keeps
    the id given."""
    info = {"id": "openai-community/gpt2", "sha": "a" * 40}
    with (
        _patch_hf_calls(hub_info=info, card_data={"license": "other"}),
        patch(
            "pitloom.extract.remote.huggingface_fetch._detect_license_from_hf_files",
            return_value=(None, None),
        ) as detect,
    ):
        model = read_huggingface(f"{_HUB}gpt2/tree/main")
    detect.assert_called_once()
    assert detect.call_args.args[1] == "openai-community/gpt2"
    assert model.resolve_name()[0] == "gpt2"
