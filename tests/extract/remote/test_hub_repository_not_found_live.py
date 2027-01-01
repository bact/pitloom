# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Against the real Hugging Face Hub: a model id it knows no model for is
refused (``input-not-found/hub``), while a gated model and an id in
another letter case are read. Asked without a token unless ``HF_TOKEN``
is set; none of these answers depends on one.

A rate limit or an outage is not an answer: Pitloom then warns and reads
the id as given, which :func:`_answered_by_the_hub` reports as a network
failure, not as a wrong answer.

See also: tests/extract/remote/test_hub_repository_not_found.py (the same
answers, mocked, on every surface).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.extract.remote._hub_api import REPOSITORY_NOT_FOUND
from pitloom.extract.remote.errors import RemoteSourceError
from tests._network import (
    network_unavailable,
    require_reachable,
    skip_on_network_error,
)

pytestmark = pytest.mark.network

#: An id no model has: its owner is not a Hub account.
_MISSING = "pitloom-no-such-owner-0/no-such-model"


@pytest.fixture(autouse=True)
def _hub_reachable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    require_reachable("https://huggingface.co/api/models/openai-community/gpt2")


@contextmanager
def _answered_by_the_hub(caplog: pytest.LogCaptureFixture) -> Iterator[None]:
    """Skip (or, strict, fail) the test if the block raises a network error or
    Pitloom says the Hub did not answer, whatever else the block did."""
    with skip_on_network_error():
        try:
            yield
        finally:
            for record in caplog.get_records("call"):
                code = getattr(record, "pitloom_code", "")
                if code in ("download-network-failed", "download-timeout"):
                    network_unavailable(record.getMessage())


def test_a_missing_model_is_refused(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING)
    with _answered_by_the_hub(caplog), pytest.raises(RemoteSourceError) as raised:
        generate_model_sbom(_MISSING, output_path=Path("o.json"))
    assert raised.value.code == REPOSITORY_NOT_FOUND
    assert raised.value.pitloom_code == "input-not-found/hub"
    assert not Path("o.json").exists()


@pytest.mark.parametrize(
    ("target", "name"),
    [
        ("google/gemma-2b", "google/gemma-2b"),
        # One in another case takes the Hub's spelling.
        ("OpenAI-Community/GPT2", "openai-community/gpt2"),
    ],
    ids=["gated", "other-case"],
)
def test_a_model_the_hub_knows_is_read(
    target: str, name: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    with _answered_by_the_hub(caplog):
        sbom = json.loads(generate_model_sbom(target))
    names = {e.get("name") for e in sbom["@graph"] if e.get("type") == "ai_AIPackage"}
    assert names == {name}
