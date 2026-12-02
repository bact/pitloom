# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.hub_areas` (one list of the Hub's non-owner
path segments for every reader) and :mod:`pitloom.core.model_stub` (the
mark of a base-model stub).

See also: tests/assemble/test_ai_base_model.py (the stub's writer),
tests/id_registry/test_hub_model_identity.py (the registry leaves it out).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import os
import re
import subprocess  # nosec B404 -- runs this interpreter on fixed code
import sys
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.dataset_names import is_hub_repo_id
from pitloom.core.hub_areas import HUB_GIT_AREAS, HUB_NOT_OWNERS
from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT, is_base_model_stub

_READERS = (
    "pitloom.core.hub_areas",
    "pitloom.assemble.spdx3._ai_base_model",
    "pitloom.extract.ai_model._gguf_datasets",
    "pitloom.extract.remote.git_url",
    "pitloom.id_registry",
)


def test_one_list_holds_the_repository_areas_and_the_site_pages() -> None:
    assert HUB_GIT_AREAS == {"spaces", "datasets"}
    assert HUB_GIT_AREAS < HUB_NOT_OWNERS
    assert {"api", "blog", "collections", "docs", "papers"} < HUB_NOT_OWNERS
    # Each is spelt as a one-part id would be, in lower case: a caller folds.
    assert all(is_hub_repo_id(a) and a == a.lower() for a in HUB_NOT_OWNERS)


@pytest.mark.parametrize("first", _READERS)
def test_the_readers_import_whichever_is_first(first: str) -> None:
    """No circular import: a fresh interpreter starts at each reader."""
    code = "".join(f"import {name}\n" for name in (first, *_READERS))
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, sys.path))}
    result = subprocess.run(  # nosec B603 -- this interpreter, fixed code
        [sys.executable, "-c", code], capture_output=True, check=False, env=env
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")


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
    ],
    ids=["other-ref", "no-ref", "marked", "marked-enriched", "package", "dataset"]
    + ["no-element", "none"],
)
def test_a_stub_is_a_model_with_the_marked_reference(obj: object, stub: bool) -> None:
    assert is_base_model_stub(obj) is stub


def test_the_user_docs_list_every_reserved_name() -> None:
    """Drift guard: the user docs name exactly the reserved Hub names."""
    docs = Path(__file__).resolve().parents[2] / "docs" / "ai-model-formats-fields.md"
    text = docs.read_text(encoding="utf-8")
    para = text[text.index("Reserved Hub names.") : text.index("## Where each field")]
    named = set(re.findall(r"`([a-z]+)`", para.split("No user")[0]))
    assert named == HUB_NOT_OWNERS
