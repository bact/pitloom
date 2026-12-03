# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.hub_areas` (one list of the Hub's non-owner
path segments for every reader).

See also: tests/core/test_model_stub.py (the mark of a base-model stub).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import os
import re
import subprocess  # nosec B404 -- runs this interpreter on fixed code
import sys
from pathlib import Path

import pytest

from pitloom.core.hub_areas import (
    HUB_GIT_AREAS,
    HUB_NOT_OWNERS,
    HUB_SITE_PAGES,
    first_part_reserved,
    hub_area_url_short,
    hub_url_dot_segment,
    is_hub_git_area,
    is_hub_model_id,
)
from pitloom.core.hub_repo_id import is_hub_repo_id

_READERS = (
    "pitloom.core.hub_areas",
    "pitloom.assemble.spdx3._ai_base_model",
    "pitloom.extract.ai_model._gguf_datasets",
    "pitloom.extract.remote.git_url",
    "pitloom.extract.remote._hub_url",
    "pitloom.id_registry",
)


def test_one_list_holds_the_repository_areas_and_the_site_pages() -> None:
    assert HUB_GIT_AREAS == {"spaces", "datasets", "kernels"}
    assert HUB_GIT_AREAS < HUB_NOT_OWNERS
    assert {"api", "blog", "collections", "docs", "learn", "papers"} < HUB_NOT_OWNERS
    # Each is spelt as a one-part id would be, in lower case: a caller folds.
    assert all(is_hub_repo_id(a) and a == a.lower() for a in HUB_NOT_OWNERS)
    assert HUB_SITE_PAGES == HUB_NOT_OWNERS - HUB_GIT_AREAS


@pytest.mark.parametrize(
    ("name", "reserved"),
    [
        ("docs/hub", True),
        ("Kernels/gemm", True),
        ("models", True),
        ("docsx/hub", False),
        ("o/docs", False),
        ("\u212aernels/x", False),  # the Kelvin sign folds to k: not ASCII
        ("", False),
    ],
    ids=["page", "area-case", "one-part", "prefix", "second", "kelvin", "empty"],
)
def test_first_part_reserved_folds_ascii_only(name: str, reserved: bool) -> None:
    assert first_part_reserved(name) is reserved
    assert is_hub_model_id(name) is (is_hub_repo_id(name) and not reserved)


@pytest.mark.parametrize(
    ("part", "area"),
    [
        ("datasets", True),
        ("SPACES", True),
        ("\u212aernels", False),  # str.lower folds the Kelvin sign to k
        ("docs", False),
        ("", False),
    ],
    ids=["area", "area-case", "kelvin", "site-page", "empty"],
)
def test_is_hub_git_area_folds_ascii_only(part: str, area: bool) -> None:
    assert is_hub_git_area(part) is area


@pytest.mark.parametrize(
    ("url", "short"),
    [
        ("https://huggingface.co/kernels/org", True),
        ("https://HF.co/Spaces", True),
        ("http://www.huggingface.co/spaces/o/?x=1", True),
        ("https://huggingface.co/kernels//o", True),
        ("https://huggingface.co/datasets/", True),
        ("https://huggingface.co/Datasets/squad?x=1", False),
        ("https://huggingface.co/\u212aernels/org", False),
        ("https://huggingface.co/kernels/o/n", False),
        ("https://huggingface.co/spaces/o/n/tree/main/x", False),
        # Counted before a page kind: the repository part.
        ("https://huggingface.co/kernels/o/tree/main", True),
        ("https://huggingface.co/spaces/o/blob/main/app.py", True),
        ("https://huggingface.co/spaces/o/resolve/main/a.bin", True),
        # A dataset's page kind is looked for from its name position too:
        # datasets/tree/main is datasets/tree (the clone then says).
        ("https://huggingface.co/datasets/tree/main", False),
        ("https://huggingface.co/datasets/squad/tree/main", False),
        ("https://huggingface.co/datasets/raw/mydata", False),
        ("https://huggingface.co/datasets/edit/mydata/tree/main", False),
        ("https://huggingface.co/datasets/tree/mydata.git", False),
        ("https://huggingface.co/datasets/commits/d/blob/main/x", False),
        ("https://huggingface.co/spaces/o/tree", False),  # a Space named tree
        ("https://huggingface.co/spaces/raw/foo", False),  # owner named raw
        ("https://huggingface.co/kernels/commit/gemm", False),
        ("https://huggingface.co/o/m", False),
        ("https://huggingface.co/", False),
        ("https://github.com/kernels/org", False),
        ("https://huggingface.co.evil/spaces/o", False),
        ("https://hugg\u0131ngface.co/spaces/o", False),  # dotless i: not ASCII
    ],
    ids=[
        "kernel-org",
        "area-case",
        "query",
        "empty-part",
        "dataset-area",
        "dataset-one-part",
        "kelvin",
        "kernel",
        "space-folder",
        "kernel-org-page",
        "space-owner-file",
        "space-owner-resolve",
        "dataset-owner-named-tree-short",
        "dataset-one-part-page",
        "dataset-owner-named-raw",
        "dataset-owner-named-edit-page",
        "dataset-owner-named-tree-git",
        "dataset-owner-named-commits-file",
        "space-named-tree",
        "space-owner-named-raw",
        "kernel-owner-named-commit",
        "model",
        "host-only",
        "other-host",
        "lookalike-host",
        "dotless-i-host",
    ],
)
def test_hub_area_url_short_names_no_repository(url: str, short: bool) -> None:
    """A Space or kernel needs three parts, a dataset two (``squad``)."""
    assert hub_area_url_short(url) is short


@pytest.mark.parametrize(
    ("url", "dotted"),
    [
        ("https://huggingface.co/spaces/./o", True),
        ("https://huggingface.co/kernels/acme/gemm/../..", True),
        ("https://hf.co/spaces/%2e%2E/o/m", True),
        ("https://huggingface.co/o/m/.%2e?x=1", True),
        ("https://huggingface.co/o/m/...", False),
        ("https://huggingface.co/o/m.", False),
        ("https://huggingface.co/o/m?x=/../", False),
        ("https://github.com/o/../m", False),
    ],
    ids=["dot", "dot-dot", "encoded", "mixed", "three", "suffix", "query", "other"],
)
def test_hub_url_dot_segment(url: str, dotted: bool) -> None:
    """A ``.`` or ``..`` part of a Hub URL's path, decoded; not its query."""
    assert hub_url_dot_segment(url) is dotted


@pytest.mark.parametrize("first", _READERS)
def test_the_readers_import_whichever_is_first(first: str) -> None:
    """No circular import: a fresh interpreter starts at each reader."""
    code = "".join(f"import {name}\n" for name in (first, *_READERS))
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, sys.path))}
    result = subprocess.run(  # nosec B603 -- this interpreter, fixed code
        [sys.executable, "-c", code], capture_output=True, check=False, env=env
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")


def test_the_user_docs_list_every_reserved_name() -> None:
    """Drift guard: the user docs name exactly the reserved Hub names."""
    docs = Path(__file__).resolve().parents[2] / "docs" / "ai-model-formats-fields.md"
    text = docs.read_text(encoding="utf-8")
    para = text[text.index("Reserved Hub names.") : text.index("## Where each field")]
    named = set(re.findall(r"`([a-z]+)`", para.split("No user")[0]))
    assert named == HUB_NOT_OWNERS
