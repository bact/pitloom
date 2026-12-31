# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.model_stub` (the mark of a base-model stub).

See also: tests/assemble/test_ai_base_model.py (the stub's writer),
tests/id_registry/test_hub_model_identity.py (the registry leaves it out),
tests/core/test_hub_areas.py (the Hub's reserved names).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.model_stub import (
    BASE_MODEL_LONG_URL_COMMENT,
    BASE_MODEL_REF_COMMENT,
    BASE_MODEL_STUB_COMMENT,
    BASE_MODEL_UNLOCATED_COMMENT,
    is_base_model_stub,
)


def _ref(comment: str | None) -> spdx3.ExternalRef:
    return spdx3.ExternalRef(
        externalRefType=spdx3.ExternalRefType.altWebPage,
        locator=["https://huggingface.co/o/m"],
        comment=comment,
    )


@pytest.mark.parametrize(
    ("obj", "stub"),
    [
        (spdx3.ai_AIPackage(name="o/m", externalRef=[_ref("x")]), False),
        (spdx3.ai_AIPackage(name="o/m"), False),
        (spdx3.ai_AIPackage(externalRef=[_ref(BASE_MODEL_REF_COMMENT)]), True),
        (
            spdx3.ai_AIPackage(
                name="o/m",
                description="enriched",
                externalRef=[_ref("Model page URL"), _ref(BASE_MODEL_REF_COMMENT)],
            ),
            True,
        ),
        # The mark is a model's: the same reference on another type is none.
        (spdx3.software_Package(externalRef=[_ref(BASE_MODEL_REF_COMMENT)]), False),
        (
            spdx3.dataset_DatasetPackage(externalRef=[_ref(BASE_MODEL_REF_COMMENT)]),
            False,
        ),
        (object(), False),
        (None, False),
        # A digest is of content read: a described model, whatever its mark.
        (
            spdx3.ai_AIPackage(
                name="o/m",
                externalRef=[_ref(BASE_MODEL_REF_COMMENT)],
                verifiedUsing=[
                    spdx3.Hash(algorithm=spdx3.HashAlgorithm.sha256, hashValue="0" * 64)
                ],
            ),
            False,
        ),
        (
            spdx3.ai_AIPackage(
                externalRef=[_ref(BASE_MODEL_REF_COMMENT)], verifiedUsing=[]
            ),
            True,
        ),
        # A stub with no locator is marked by its own comment.
        (spdx3.ai_AIPackage(name="Gpt2", comment=BASE_MODEL_STUB_COMMENT), True),
        (spdx3.ai_AIPackage(name="Gpt2", comment="x"), False),
        (spdx3.ai_AIPackage(name="Gpt2", comment="Base model notes"), False),
        (spdx3.ai_AIPackage(name="Gpt2", comment=BASE_MODEL_UNLOCATED_COMMENT), True),
        (spdx3.ai_AIPackage(name="Gpt2", comment=BASE_MODEL_LONG_URL_COMMENT), True),
        (
            spdx3.software_Package(name="Gpt2", comment=BASE_MODEL_STUB_COMMENT),
            False,
        ),
        (
            spdx3.ai_AIPackage(
                name="Gpt2",
                comment=BASE_MODEL_STUB_COMMENT,
                verifiedUsing=[
                    spdx3.Hash(algorithm=spdx3.HashAlgorithm.sha256, hashValue="0" * 64)
                ],
            ),
            False,
        ),
    ],
    ids=["other-ref", "no-ref", "marked", "marked-enriched", "package", "dataset"]
    + ["no-element", "none", "marked-digest", "marked-no-digest"]
    + ["comment", "other-comment", "mark-like-comment", "unlocated-comment"]
    + ["long-url-comment"]
    + ["comment-package", "comment-digest"],
)
def test_a_stub_is_a_model_with_the_marked_reference(obj: object, stub: bool) -> None:
    assert is_base_model_stub(obj) is stub
