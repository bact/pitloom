# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the run record keeps of a Hub address that names a revision (key
``asked``): the model's files are read at the default branch.

See also: tests/extract/remote/test_huggingface_revision.py (the commit
read).
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from pitloom.assemble import generate, generate_model_sbom
from pitloom.assemble.spdx3._run_record_check import _asked_valid
from pitloom.core.hub_model_url import asked_of_hub_url
from pitloom.messages import CodedValueError
from tests.assemble._run_record import run_records
from tests.conformance.g7ai_shared import without_licence_database
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

_SHA = "0123456789abcdef0123456789abcdef01234567"
_HUB = "https://huggingface.co/acme/model"
_TOKEN = "hf_" + "AbCdEfGhIjKlMnOpQrStUvWxYzAbCdEfGh"


@pytest.fixture(autouse=True)
def _no_licence_database() -> Iterator[None]:
    with without_licence_database():
        yield


@pytest.mark.parametrize(
    ("source", "asked"),
    [
        (f"{_HUB}/tree/main-v2", (_HUB, "main-v2")),
        (f" {_HUB}/blob/v1.0/README.md?x=1 ", (_HUB, "v1.0")),
        (f"{_HUB}/tree/refs/pr/1", (_HUB, "refs/pr/1")),
        (f"{_HUB}/tree/a%2Fb", (_HUB, "a%2Fb")),
        ("http://hf.co/acme/model/tree/v1", ("http://hf.co/acme/model", "v1")),
        (f"{_HUB}/commit/{'f' * 40}", (_HUB, "f" * 40)),
        (f"{_HUB}/tree/{_TOKEN}", (_HUB, "hf_***")),
        (f"{_HUB}/tree/a%3Ftoken%3Db%0A", (_HUB, "a?token=***%0A")),
        (f"{_HUB}/commit/{_SHA}", None),
        (f"{_HUB}/commit/{_SHA.upper()}", None),
        (f"{_HUB}/tree/main", None),
        (_HUB, None),
        ("acme/model", None),
    ],
    ids=[
        "branch", "file-page", "hub-ref", "as-written", "as-typed", "other-commit",
        "token", "masked-decoded", "the-commit-read", "upper-case",
        "default-branch", "no-revision", "id",
    ],
)  # fmt: skip
def test_a_revision_asked_for_and_not_read(
    source: str, asked: tuple[str, str] | None
) -> None:
    found = asked_of_hub_url(source, _SHA)
    assert found == (asked and {"target": asked[0], "revision": asked[1]})
    assert found is None or _asked_valid(found)


@pytest.mark.parametrize("hub_info", [{"sha": _SHA}, {}], ids=["sha", "no-sha"])
def test_the_run_record_of_a_hub_model(hub_info: dict[str, Any]) -> None:
    """Known commit or not, by either library entry; without a revision the
    record has no key."""
    for make in (generate_model_sbom, generate):
        with _patch_hf_calls(hub_info=hub_info):
            pinned = make(f"{_HUB}/tree/main-v2")
            plain = make(_HUB)
        (record,) = run_records(pinned)
        assert record["asked"] == {"target": _HUB, "revision": "main-v2"}
        assert "asked" not in run_records(plain)[0]


def test_a_revision_too_long_once_masked_is_refused() -> None:
    with pytest.raises(CodedValueError, match="longer than 2048 characters"):
        generate_model_sbom(f"{_HUB}/tree/v" + ";token=a" * 250)
