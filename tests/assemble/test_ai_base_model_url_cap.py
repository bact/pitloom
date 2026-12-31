# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A base model's URL longer than a model's name may be is no locator.

See also: tests/assemble/test_ai_base_model.py (the stub and its locator).
"""

from __future__ import annotations

from typing import cast

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model import _add_base_model_lineage
from pitloom.assemble.spdx3._ai_package import _build_ai_package, _LineageContext
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.model_name_cap import MAX_MODEL_NAME_CHARS
from pitloom.core.model_stub import BASE_MODEL_LONG_URL_COMMENT
from pitloom.export.spdx3_json import Spdx3JsonExporter

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

_LINE = "larger than the 1024-character name cap; base model URL not recorded"


@pytest.mark.parametrize("over", [0, 1], ids=["at-the-cap", "over"])
@pytest.mark.parametrize("display", [False, True], ids=["text", "display-name"])
def test_a_url_over_the_name_cap_is_no_locator(
    caplog: pytest.LogCaptureFixture, display: bool, over: int
) -> None:
    url = "https://h.example/".ljust(MAX_MODEL_NAME_CHARS + over, "a")
    model = AiModelMetadata(name="tuned", base_models=["Base" if display else url])
    if display:
        model.base_model_details = {0: BaseDetail(display=True, url=url)}
    ci, exporter = _make_ci(), Spdx3JsonExporter()
    package = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(package)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    _add_base_model_lineage(package, model, ctx)
    (stub,) = (
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage) and obj is not package
    )
    located = [
        str(at)
        for ref in stub.externalRef
        for at in cast(spdx3.ExternalRef, ref).locator
    ]
    said = [
        r.getMessage() for r in caplog.records if "base model URL" in r.getMessage()
    ]
    if over:
        assert not located and stub.comment == BASE_MODEL_LONG_URL_COMMENT
        assert len(said) == 1 and _LINE in said[0]
    else:
        assert located == [url] and not said
