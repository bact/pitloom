# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hugging Face model card's ``license`` that is no text is refused.

See also: test_huggingface_license_models.py (the licences read).
"""

from __future__ import annotations

import pytest

from pitloom.extract.remote._hub_claims import HubRepo
from pitloom.extract.remote.huggingface_fetch import _resolve_license
from tests.extract.remote.hf_patches._hf_patches_base import fake_hub

_REPO = HubRepo("https://huggingface.co/o/m")


@pytest.mark.parametrize(
    "stated",
    [float("nan"), 1e-7, 3, True, False, {"a": "b"}, [3]],
    ids=["nan", "float", "int", "true", "false", "mapping", "list"],
)
def test_a_card_licence_that_is_no_text_is_refused(
    stated: object, caplog: pytest.LogCaptureFixture
) -> None:
    hub = fake_hub()
    provenance: dict[str, str] = {}
    value, *rest = _resolve_license(
        hub, {"card_data": {"license": stated}}, "o/m", provenance, _REPO
    )
    assert (value, rest, provenance) == (None, [None, None, False], {})
    assert [getattr(r, "pitloom_code", None) for r in caplog.records] == [
        "card-malformed"
    ]


@pytest.mark.parametrize("stated", [["mit"], " ", None, []], ids=str)
def test_a_card_licence_of_a_shape_that_holds_text_is_not_warned_about(
    stated: object, caplog: pytest.LogCaptureFixture
) -> None:
    value, *_ = _resolve_license(
        fake_hub(), {"card_data": {"license": stated}}, "o/m", {}, _REPO
    )
    assert value == ("mit" if stated == ["mit"] else None)
    assert not caplog.records
